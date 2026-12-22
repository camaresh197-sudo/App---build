"""duo_grope_pj ("Jake's mom plays with Jeff all day"): Patrick steps in and cups Jeff's crotch with his right hand and
gives it three squeezes; Jeff arches back, one hand at his mouth, the other patting the top of Patrick's (starfish) head.

Re-solved on the CURRENT rigs/meshes (the shipped clip was aimed at the old bodies: Patrick's fingertips ended up
buried in Jeff's shorts, Jeff's hand sat above/inside Patrick's mohawk, and the fingers only closed once instead of
squeezing three times).  The body action (step in, arch back, head, legs, Patrick's free arm, cape/tails) is the
shipped clip sampled frame by frame; only the two grope arms are re-solved in world space against the posed partner
mesh:
  * P right arm: palm on the front of Jeff's shorts over the crotch, 3 squeezes on the beat (hits 14 / 22 / 30: fingers
    close and the palm presses ~1 cm into the cloth, then eases back), reach-in from the front, release out to the side.
  * J left arm: big sweep up from behind, hand lying flat on the top of Patrick's starfish head / mohawk, patting down
    on 19 / 27 / 35 (raised ~1.8 cm on 23 / 31), then back down behind him.
The pat hand is solved once at the down-pat contact (on the crown) and lifted along the crown normal, so the pat
height is smooth; the grope hand re-solves its wrist against a height-field of Jeff's posed shorts (1.5 mm grid)
so the palm presses ~1 cm into the cloth at each squeeze and clears it by 3 mm between squeezes, and its reach-in
arcs out in front of Jeff so the fingers never pass through the shorts on the way in.
Authored directly on the two GLB rigs with tools/pillar_anims glb_io/anims/bake (no Blender needed to bake)
and stripped/re-appended like intro_blow.py's duo_blow.  Start/end frames keep the shipped arm pose so the
crossfade from/to duo_groove in boss.gd is unchanged.

    python3 tools/boss_duet/grope_pj.py                 # diagnostics, writes nothing
    python3 tools/boss_duet/grope_pj.py --bake [J.glb P.glb]
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'pillar_anims'))
from glb_io import GLB, Rig, Clip, qmat, mat2q, mat_slerp, short_arc, rot_axis
from anims import unit, EASE, I3, clone
from bake import add_clip

J_GLB = os.path.join(ROOT, 'godot', 'hula', 'art', 'jeff_boss.glb')
P_GLB = os.path.join(ROOT, 'godot', 'hula', 'art', 'patrick.glb')
CLIP = 'duo_grope_pj'
GAP = 0.75
J_OFF = np.array([-GAP / 2, 0.0, 0.0])
P_OFF = np.array([GAP / 2, 0.0, 0.0])
FPS = 30
N_FR = 46
DUR = N_FR / FPS
HITS = (14 / FPS, 22 / FPS, 30 / FPS)          # the three squeeze frames (data_boss_moves.json hit times)
FINGER_PRE = ('index', 'middle', 'ring', 'pinky', 'thumb')


# ----------------------------------------------------------------------------- small math helpers
def sstep(a, b, x):
    if b == a:
        return 1.0 if x >= b else 0.0
    u = min(max((x - a) / (b - a), 0.0), 1.0)
    return u * u * (3.0 - 2.0 * u)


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


def slerp3(A, B, w):
    if w <= 0.0:
        return A
    if w >= 1.0:
        return B
    return mat_slerp(A, B, w)


def scale_rot(M, k):
    """scale the angle of a rotation matrix (k=1 keeps M, k=0 -> identity)"""
    if abs(k - 1.0) < 1e-9:
        return M
    q = mat2q(M)
    if q[3] < 0:
        q = -q
    ang = 2.0 * float(np.arccos(np.clip(q[3], -1.0, 1.0)))
    s = float(np.linalg.norm(q[:3]))
    if ang < 1e-4 or s < 1e-9:
        return I3.copy()
    return rot_axis(q[:3] / s, np.degrees(ang) * k)


# ----------------------------------------------------------------------------- rig helpers
def wdel(rig, pose):
    """world rotation delta per joint slot from a pose's E dict"""
    D = {}
    for k in rig.order:
        p = rig.jparent[k]
        Ek = pose['E'].get(rig.jname[k], I3)
        D[k] = Ek if p < 0 else D[p] @ Ek
    return D


def jpos(rig, pose, name):
    return rig.pose_world(pose)[rig.jidx[name]][:3, 3]


def finger_keys(rig, side):
    out = []
    for n in rig.jname:
        if n.startswith(FINGER_PRE) and (n.endswith('.' + side) or n.endswith('_' + side)):
            out.append(n)
    return out


def get_fingers(rig, poseE, side):
    return {k: np.array(poseE.get(k, I3), float) for k in finger_keys(rig, side)}


def mix_fingers(A, B, w):
    out = {}
    for k in A:
        a = A[k]
        b = B.get(k, I3)
        out[k] = a if (w <= 0.0 or np.abs(a - b).max() < 1e-9) else (b if w >= 1.0 else mat_slerp(a, b, w))
    return out


def set_fingers(pose, fing):
    for k, M in fing.items():
        if np.abs(M - I3).max() > 1e-9:
            pose['E'][k] = M
        else:
            pose['E'].pop(k, None)
    return pose


def arm_stat(rig, side):
    ki = rig.jidx
    S0 = rig.P0[ki['upperarm.' + side]]
    E0 = rig.P0[ki['forearm.' + side]]
    W0 = rig.P0[ki['hand.' + side]]
    kn = 'middle.1.' + side if ('middle.1.' + side) in ki else 'middle_1.' + side
    K0 = rig.P0[ki[kn]]
    return dict(S0=S0, W0=W0, K0=K0, d0u=unit(E0 - S0), d0f=unit(W0 - E0), d0h=unit(K0 - W0),
                L1=float(np.linalg.norm(E0 - S0)), L2=float(np.linalg.norm(W0 - E0)),
                palm_off=0.55 * (K0 - W0))


def hand_rest(rig, side):
    """rest-pose vertices dominated by hand.side + its fingers -> (pos, jn, wt)"""
    P = []; Jn = []; Wt = []
    for nm, pos, jn, wt in rig.parts:
        dom = jn[np.arange(len(jn)), wt.argmax(1)]
        names = np.array([rig.jname[k] for k in dom])
        sel = np.array([(s == 'hand.' + side or (s.startswith(FINGER_PRE) and (s.endswith('.' + side) or s.endswith('_' + side)))) for s in names])
        if sel.any():
            P.append(pos[sel]); Jn.append(jn[sel]); Wt.append(wt[sel])
    return np.vstack(P), np.vstack(Jn), np.vstack(Wt)


def skin_pts(rig, pose, parts, off):
    M = rig.pose_world(pose)
    A = np.einsum('kij,kjl->kil', M, rig.ibm)
    pos, jn, wt = parts
    ph = np.concatenate([pos, np.ones((len(pos), 1))], 1)
    o = np.zeros((len(pos), 4))
    for c in range(4):
        wc = wt[:, c]
        m = wc > 1e-6
        if m.any():
            o[m] += wc[m, None] * np.einsum('mij,mj->mi', A[jn[m, c]], ph[m])
    return o[:, :3] + off


class Soup:
    """skinned triangle soup of a GLB, posed on demand (for mesh-accurate hand clearance)"""
    def __init__(self, glb):
        self.prims = []
        for n in glb.js['nodes']:
            if 'mesh' not in n or 'skin' not in n:
                continue
            m = glb.js['meshes'][n['mesh']]
            if any(s in str(m.get('name', '')).lower() for s in ('drool', 'lash')):
                continue
            for pr in m['primitives']:
                at = pr['attributes']
                if 'JOINTS_0' not in at or 'indices' not in pr:
                    continue
                pos = glb.acc(at['POSITION']).astype(float)
                jn = glb.acc(at['JOINTS_0']).astype(int)
                wt = glb.acc(at['WEIGHTS_0']).astype(float)
                if wt.max() > 2.0:
                    wt = wt / 255.0
                idx = glb.acc(pr['indices']).astype(int).reshape(-1, 3)
                self.prims.append((pos, jn, wt, idx))

    def posed_tris(self, rig, pose, off):
        M = rig.pose_world(pose)
        A_sk = np.einsum('kij,kjl->kil', M, rig.ibm)
        As = []; Bs = []; Cs = []
        for pos, jn, wt, idx in self.prims:
            ph = np.concatenate([pos, np.ones((len(pos), 1))], 1)
            o = np.zeros((len(pos), 4))
            for c in range(4):
                wc = wt[:, c]
                m = wc > 1e-6
                if m.any():
                    o[m] += wc[m, None] * np.einsum('mij,mj->mi', A_sk[jn[m, c]], ph[m])
            v = o[:, :3] + off
            As.append(v[idx[:, 0]]); Bs.append(v[idx[:, 1]]); Cs.append(v[idx[:, 2]])
        return np.vstack(As), np.vstack(Bs), np.vstack(Cs)


def surface_hit(tris, axis, q, front=True):
    """extreme hit coordinate along `axis` at q's position in the perpendicular plane (front=True: max)"""
    A, B, C = tris
    u, w = [i for i in range(3) if i != axis]
    Auv = A[:, [u, w]]
    v0 = B[:, [u, w]] - Auv
    v1 = C[:, [u, w]] - Auv
    det = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
    ok = np.abs(det) > 1e-12
    if not ok.any():
        return None
    A = A[ok]; B = B[ok]; C = C[ok]; v0 = v0[ok]; v1 = v1[ok]; det = det[ok]; Auv = Auv[ok]
    p = q[[u, w]] - Auv
    uu = (p[:, 0] * v1[:, 1] - p[:, 1] * v1[:, 0]) / det
    vv = (v0[:, 0] * p[:, 1] - v0[:, 1] * p[:, 0]) / det
    m = (uu >= -1e-9) & (vv >= -1e-9) & (uu + vv <= 1.0 + 1e-9)
    if not m.any():
        return None
    zz = A[m, axis] + uu[m] * (B[m, axis] - A[m, axis]) + vv[m] * (C[m, axis] - A[m, axis])
    return float(zz.max()) if front else float(zz.min())


def hand_delta(st, pn_rest, f_dir, n_palm):
    """world hand rotation delta taking the rest hand (finger dir d0h, palm normal pn_rest) to
    fingers along f_dir with the palm facing n_palm"""
    y0 = st['d0h']
    z0 = unit(pn_rest - float(pn_rest @ y0) * y0)
    x0 = np.cross(y0, z0)
    y1 = unit(f_dir)
    z1 = unit(n_palm - float(n_palm @ y1) * y1)
    x1 = np.cross(y1, z1)
    R0 = np.stack([x0, y0, z0], axis=1)
    R1 = np.stack([x1, y1, z1], axis=1)
    return R1 @ R0.T


def ik_arm(rig, pose, st, side, W, Dh, pole):
    """2-bone IK: place the wrist at W (rig-local) with elbow hinted toward `pole`; hand world delta = Dh.
    Hand/finger keys are left untouched (caller sets fingers); torso/shoulder E keys are kept."""
    q = clone(pose)
    D = wdel(rig, q)
    k_up = rig.jidx['upperarm.' + side]
    Dpar = D[rig.jparent[k_up]]
    S = rig.pose_world(q)[k_up][:3, 3]
    L1, L2 = st['L1'], st['L2']
    v = W - S
    d = float(np.linalg.norm(v))
    d2 = float(np.clip(d, abs(L1 - L2) + 0.005, L1 + L2 - 0.002))
    a = v / max(d, 1e-9)
    pl = np.asarray(pole, float)
    perp = pl - float(pl @ a) * a
    if np.linalg.norm(perp) < 1e-5:
        perp = np.cross(a, [0.0, 0.0, 1.0])
    perp = unit(perp)
    x = (L1 * L1 - L2 * L2 + d2 * d2) / (2 * d2)
    h = float(np.sqrt(max(L1 * L1 - x * x, 0.0)))
    El = S + x * a + h * perp
    W2 = S + d2 * a
    du = unit(El - S)
    df = unit(W2 - El)
    Du = short_arc(st['d0u'], du)
    Df = short_arc(st['d0f'], df)
    q['E']['upperarm.' + side] = Dpar.T @ Du
    q['E']['forearm.' + side] = Du.T @ Df
    q['E']['hand.' + side] = Df.T @ Dh
    return q, float(np.linalg.norm(W - W2))


def blend_arm(rig, pose_ship, pose_auth, side, w):
    """w=0 -> shipped arm chain, w=1 -> authored arm chain (fingers included)"""
    if w <= 0.0:
        return pose_ship
    out = clone(pose_auth)
    keys = ['upperarm.' + side, 'forearm.' + side, 'hand.' + side] + finger_keys(rig, side)
    for k in keys:
        a = pose_auth['E'].get(k, I3)
        b = pose_ship['E'].get(k, I3)
        if np.abs(a - b).max() < 1e-12:
            continue
        M = slerp3(b, a, w)
        if np.abs(M - I3).max() > 1e-9:
            out['E'][k] = M
        else:
            out['E'].pop(k, None)
    return out


# ----------------------------------------------------------------------------- model
class HeightField:
    """front-most (max coordinate along `axis`) surface height on a 2D grid in the other two axes, from a posed triangle soup.
    Query: signed clearance of points = p[axis] - surface (negative = behind the front surface = inside the mesh)."""
    def __init__(self, tris, axis, u_bounds, w_bounds, cell=0.0015):
        A, B, C = tris
        self.axis = axis
        self.u, self.w = [i for i in range(3) if i != axis]
        u0, u1 = u_bounds; w0, w1 = w_bounds
        self.u0, self.w0, self.cell = u0, w0, cell
        nu = int(np.ceil((u1 - u0) / cell)); nw = int(np.ceil((w1 - w0) / cell))
        zb = np.full((nw, nu), -1e18)
        au = A[:, self.u]; aw = A[:, self.w]; az = A[:, axis]
        bu = B[:, self.u]; bw = B[:, self.w]; bz = B[:, axis]
        cu = C[:, self.u]; cw = C[:, self.w]; cz = C[:, axis]
        # keep triangles whose 2D bbox overlaps the grid
        m = ((np.maximum(np.maximum(au, bu), cu) > u0) & (np.minimum(np.minimum(au, bu), cu) < u1) &
             (np.maximum(np.maximum(aw, bw), cw) > w0) & (np.minimum(np.minimum(aw, bw), cw) < w1))
        idx = np.where(m)[0]
        for i in idx:
            iu0 = max(int((min(au[i], bu[i], cu[i]) - u0) / cell), 0); iu1 = min(int((max(au[i], bu[i], cu[i]) - u0) / cell), nu - 1)
            iw0 = max(int((min(aw[i], bw[i], cw[i]) - w0) / cell), 0); iw1 = min(int((max(aw[i], bw[i], cw[i]) - w0) / cell), nw - 1)
            if iu1 < iu0 or iw1 < iw0:
                continue
            v0u = bu[i] - au[i]; v0w = bw[i] - aw[i]; v1u = cu[i] - au[i]; v1w = cw[i] - aw[i]
            det = v0u * v1w - v0w * v1u
            if abs(det) < 1e-14:
                continue
            xs = u0 + (np.arange(iu0, iu1 + 1) + 0.5) * cell
            ys = w0 + (np.arange(iw0, iw1 + 1) + 0.5) * cell
            px = xs[None, :] - au[i]; py = ys[:, None] - aw[i]
            uu = (px * v1w - py * v1u) / det
            vv = (v0u * py - v0w * px) / det
            ins = (uu >= -1e-6) & (vv >= -1e-6) & (uu + vv <= 1.0 + 1e-6)
            if not ins.any():
                continue
            z = az[i] + uu * (bz[i] - az[i]) + vv * (cz[i] - az[i])
            sub = zb[iw0:iw1 + 1, iu0:iu1 + 1]
            np.maximum(sub, np.where(ins, z, -1e18), out=sub)
        self.zb = zb
        filled = zb > -1e17
        self.filled = filled
        iw, iu = np.where(filled)
        fu = u0 + (iu + 0.5) * cell; fw = w0 + (iw + 0.5) * cell
        from scipy.spatial import cKDTree
        self.tree = cKDTree(np.stack([fu, fw], 1))
        self.fz = zb[iw, iu]

    def clearance(self, pts):
        """min signed clearance of points to the front surface (negative = inside the mesh)."""
        pu = pts[:, self.u]; pw = pts[:, self.w]; pz = pts[:, self.axis]
        iu = np.floor((pu - self.u0) / self.cell).astype(int)
        iw = np.floor((pw - self.w0) / self.cell).astype(int)
        nw, nu = self.zb.shape
        inb = (iu >= 0) & (iu < nu) & (iw >= 0) & (iw < nw)
        res = np.empty(len(pts))
        inside = np.zeros(len(pts), bool)
        zz = np.zeros(len(pts))
        if inb.any():
            zq = self.zb[iw[inb], iu[inb]]
            inside[inb] = zq > -1e17
            zz[inb] = zq
        res[inb & inside] = pz[inb & inside] - zz[inb & inside]
        out = ~(inb & inside)
        if out.any():
            d, j = self.tree.query(np.stack([pu[out], pw[out]], 1))
            dz = np.maximum(pz[out] - self.fz[j], 0.0)
            res[out] = np.sqrt(d * d + dz * dz)
        return float(res.min())


class GropeModel:
    def __init__(self):
        self.gj = GLB(J_GLB); self.J = Rig(self.gj)
        self.gp = GLB(P_GLB); self.P = Rig(self.gp)
        self.cj = {a['name']: Clip(self.J, a) for a in self.gj.js['animations']}
        self.cp = {a['name']: Clip(self.P, a) for a in self.gp.js['animations']}
        self.shipJ = self.cj[CLIP]
        self.shipP = self.cp[CLIP]
        J, P = self.J, self.P
        self.stJ = arm_stat(J, 'L')
        self.stP = arm_stat(P, 'R')
        self.handJ = hand_rest(J, 'L')
        self.handP = hand_rest(P, 'R')
        self.soupJ = Soup(self.gj)
        self.soupP = Soup(self.gp)
        self._cache = {}

        # rest palm normals: palm faces inward toward the thigh (P right measured by finger-curl displacement; J mirrored)
        pnP = unit(np.array([0.856, -0.395, 0.333]))
        self.pnP = unit(pnP - float(pnP @ self.stP['d0h']) * self.stP['d0h'])
        pnJ = unit(np.array([-0.856, -0.395, 0.333]))
        self.pnJ = unit(pnJ - float(pnJ @ self.stJ['d0h']) * self.stJ['d0h'])

        # shipped arm states
        t4, t6 = 4 / FPS, 6 / FPS
        self.t4, self.t6, self.t14, self.t30, self.t35, self.t40 = t4, t6, 14 / FPS, 30 / FPS, 35 / FPS, 40 / FPS
        self.shipJ4 = J.clip_pose(self.shipJ, t4)
        self.shipJ40 = J.clip_pose(self.shipJ, self.t40)
        self.shipP6 = P.clip_pose(self.shipP, t6)
        self.shipP40 = P.clip_pose(self.shipP, self.t40)
        self.W4 = jpos(J, self.shipJ4, 'hand.L') + J_OFF
        self.Dh4 = wdel(J, self.shipJ4)[J.jidx['hand.L']]
        self.W6 = jpos(P, self.shipP6, 'hand.R') + P_OFF
        self.Dh6 = wdel(P, self.shipP6)[P.jidx['hand.R']]
        self.fJ_open = get_fingers(J, self.shipJ4['E'], 'L')
        self.fP_open = get_fingers(P, self.shipP6['E'], 'R')
        # cupped / patting finger poses
        self.fP_cup = get_fingers(P, P.clip_pose(self.shipP, 16 / FPS)['E'], 'R')      # shipped closed grip
        self.fJ_cup = get_fingers(J, J.clip_pose(self.shipJ, 35 / FPS)['E'], 'L')      # shipped pat curl

        # ---- hold-pose targets (bodies are static from f9 to f37)
        pj0 = J.clip_pose(self.shipJ, self.t14)
        pp0 = P.clip_pose(self.shipP, self.t14)
        trisJ = self.soupJ.posed_tris(J, pj0, J_OFF)
        trisP = self.soupP.posed_tris(P, pp0, P_OFF)
        self.trisJ_hold = trisJ
        self.trisP_hold = trisP
        self.hfJ = HeightField(trisJ, 2, (-0.70, 0.05), (0.55, 1.25))
        self.hfP = HeightField(trisP, 1, (-0.15, 0.65), (-0.35, 0.60))

        # Jeff: front of the shorts over the crotch, surface point + outward normal
        x0, y0 = -0.385, 0.895
        z0 = surface_hit(trisJ, 2, np.array([x0, y0, 0.0]))
        zxp = surface_hit(trisJ, 2, np.array([x0 + 0.02, y0, 0.0]))
        zxm = surface_hit(trisJ, 2, np.array([x0 - 0.02, y0, 0.0]))
        zyp = surface_hit(trisJ, 2, np.array([x0, y0 + 0.02, 0.0]))
        zym = surface_hit(trisJ, 2, np.array([x0, y0 - 0.02, 0.0]))
        dzdx = (zxp - zxm) / 0.04
        dzdy = (zyp - zym) / 0.04
        self.n_b = unit(np.array([-dzdx, -dzdy, 1.0]))          # outward normal of Jeff's shorts front
        self.surf_b = np.array([x0, y0, z0])
        self.palm_P_seed = self.surf_b + self.n_b * 0.025

        # Patrick: crown of the starfish head / mohawk
        x1, z1 = 0.186, 0.123
        y1 = surface_hit(trisP, 1, np.array([x1, 0.0, z1]))
        dydx = (surface_hit(trisP, 1, np.array([x1 + 0.02, 0.0, z1])) - surface_hit(trisP, 1, np.array([x1 - 0.02, 0.0, z1]))) / 0.04
        dydz = (surface_hit(trisP, 1, np.array([x1, 0.0, z1 + 0.02])) - surface_hit(trisP, 1, np.array([x1, 0.0, z1 - 0.02]))) / 0.04
        self.n_h = unit(np.array([-dydx, 1.0, -dydz]))          # outward normal of Patrick's head top
        self.surf_h = np.array([x1, y1, z1])
        self.palm_J_seed = self.surf_h + self.n_h * 0.02

        # hand orientations
        self.Dh_P = hand_delta(self.stP, self.pnP, unit(np.array([-0.30, -0.95, 0.0])), -self.n_b)
        self.Dh_J = hand_delta(self.stJ, self.pnJ, unit(np.array([0.80, -0.10, 0.60])), -self.n_h)
        self.pole_P = unit(np.array([0.30, -0.45, 0.84]))      # elbow down / forward, out in front of Jeff
        self.pole_J = unit(np.array([0.10, 0.55, -0.83]))      # elbow high and behind, over the back of P's head

        # solve the two reference contact wrist positions (used as reach/withdraw anchors)
        self.Wc14, self.poseP14, _ = self.solve_P(self.t14, 1.0, 0.003 - 0.013)
        self.Wj35, _, _ = self.solve_J(self.t35, 1.05, 0.003)            # down-pat anchor (hand planted on the head)
        self.Wj14 = self.Wj35 + self.n_h * self.pat_h(self.t14)            # entry meets the hold exactly at t14
        self.poseJ14 = None

    # ---- timing envelopes
    def sq(self, t):
        """squeeze envelope: peaks 1 on each hit (f14/f22/f30), 0 between"""
        return max(pulse(t, h - 0.09, 0.09, 0.035, 0.12) for h in HITS)

    def pat_h(self, t):
        """height of the patting hand above Patrick's head: down (0) on f19/27/35, up (1.8 cm) on f23/31"""
        keys = [(14 / FPS, 0.014), (19 / FPS, 0.0), (23 / FPS, 0.018), (27 / FPS, 0.0), (31 / FPS, 0.018), (35 / FPS, 0.0)]
        if t <= keys[0][0]:
            return keys[0][1]
        if t >= keys[-1][0]:
            return keys[-1][1]
        for (ta, va), (tb, vb) in zip(keys, keys[1:]):
            if ta <= t <= tb:
                return va + (vb - va) * EASE['smooth']((t - ta) / (tb - ta))
        return 0.0

    def press(self, t):
        return min(max(1.0 - self.pat_h(t) / 0.030, 0.0), 1.0)

    # ---- arm solvers
    def solve_pose_P(self, t, W, Dh, cs):
        """P pose at t with right-arm IK to world wrist W and current fingers (cs = 0 open .. 1 cupped)"""
        ship = self.P.clip_pose(self.shipP, t)
        p = clone(ship)
        set_fingers(p, mix_fingers(self.fP_open, self.fP_cup, cs))
        return ik_arm(self.P, p, self.stP, 'R', W - P_OFF, Dh, self.pole_P)

    def solve_P(self, t, cs, clear, settle=True):
        """solve the contact wrist so the P right hand min clearance to Jeff's mesh == clear (metres)"""
        # settle: move the wrist along the surface normal until the hand's min clearance == clear
        Dh = self.Dh_P
        W = self.palm_P_seed - Dh @ self.stP['palm_off']
        ship = self.P.clip_pose(self.shipP, t)
        p = clone(ship)
        set_fingers(p, mix_fingers(self.fP_open, self.fP_cup, cs))
        pose = None
        miss = 0.0
        best = None
        c = None
        if settle:
            for _ in range(8):
                pose, miss = ik_arm(self.P, p, self.stP, 'R', W - P_OFF, Dh, self.pole_P)
                pts = skin_pts(self.P, pose, self.handP, P_OFF)
                c = self.hfJ.clearance(pts)
                err = clear - c
                if best is None or abs(err) < abs(best[0]):
                    best = (err, W.copy(), pose, miss, c)
                if abs(err) < 0.0012:
                    break
                W = W + err * self.n_b
        else:
            pose, miss = ik_arm(self.P, p, self.stP, 'R', W - P_OFF, Dh, self.pole_P)
            pts = skin_pts(self.P, pose, self.handP, P_OFF)
            c = self.hfJ.clearance(pts)
            best = None
        if best is not None:
            _, W, pose, miss, c = best
        self._last_c = c
        return W, pose, miss

    def solve_pose_J(self, t, W, Dh, cs):
        ship = self.J.clip_pose(self.shipJ, t)
        p = clone(ship)
        set_fingers(p, mix_fingers(self.fJ_open, self.fJ_cup, cs))
        return ik_arm(self.J, p, self.stJ, 'L', W - J_OFF, Dh, self.pole_J)

    def solve_J(self, t, cs, clear, settle=True):
        Dh = self.Dh_J
        W = self.palm_J_seed - Dh @ self.stJ['palm_off']
        ship = self.J.clip_pose(self.shipJ, t)
        p = clone(ship)
        set_fingers(p, mix_fingers(self.fJ_open, self.fJ_cup, cs))
        pose = None
        miss = 0.0
        best = None
        c = None
        if settle:
            for _ in range(8):
                pose, miss = ik_arm(self.J, p, self.stJ, 'L', W - J_OFF, Dh, self.pole_J)
                pts = skin_pts(self.J, pose, self.handJ, J_OFF)
                c = self.hfP.clearance(pts)
                err = clear - c
                if best is None or abs(err) < abs(best[0]):
                    best = (err, W.copy(), pose, miss, c)
                if abs(err) < 0.0012:
                    break
                W = W + err * self.n_h
        else:
            pose, miss = ik_arm(self.J, p, self.stJ, 'L', W - J_OFF, Dh, self.pole_J)
        if best is not None:
            _, W, pose, miss, c = best
        self._last_c = c
        return W, pose, miss

    # ---- pose functions evaluated by bake.add_clip
    def fn_P(self, t):
        key = ('P', round(float(t), 6))
        if key in self._cache:
            return self._cache[key]
        P = self.P
        ship = P.clip_pose(self.shipP, t)
        if t <= self.t6 or t >= self.t40:
            out = ship
        elif t < self.t14:
            s = sstep(self.t6, 13.5 / FPS, t)
            C1 = 0.5 * (self.W6 + self.Wc14) + np.array([0.15, 0.10, 0.50])
            W = (1 - s) ** 2 * self.W6 + 2 * s * (1 - s) * C1 + s ** 2 * self.Wc14
            Dh = slerp3(self.Dh6, self.Dh_P, s)
            cs = sstep(self.t6 + 0.04, 13.5 / FPS, t) * (0.55 + 0.45 * self.sq(t))
            pose, _ = self.solve_pose_P(t, W, Dh, cs)
            w = sstep(self.t6, self.t6 + 1 / FPS, t)
            out = blend_arm(P, self.shipP6, pose, 'R', w)
        elif t <= self.t30:
            cs = 0.55 + 0.45 * self.sq(t)
            _, out, _ = self.solve_P(t, cs, 0.003 - 0.013 * self.sq(t))
        else:
            s = sstep(self.t30, 37.5 / FPS, t)
            cs = (0.55 + 0.45 * self.sq(t)) * (1.0 - sstep(self.t30, 34 / FPS, t))
            # contact wrist continuing from the last squeeze
            Wc = self._contact_wrist_P(t, cs, 0.003 - 0.013 * self.sq(t))
            ship_w = jpos(P, ship, 'hand.R') + P_OFF
            arc = np.array([0.02, 0.05, 0.14]) * np.sin(np.pi * s)
            W = (1 - s) * Wc + s * ship_w + arc
            ship_Dh = wdel(P, ship)[P.jidx['hand.R']]
            Dh = slerp3(self.Dh_P, ship_Dh, sstep(self.t30, 35 / FPS, t))
            pose, _ = self.solve_pose_P(t, W, Dh, cs)
            w = 1.0 - sstep(37 / FPS, self.t40, t)
            out = blend_arm(P, ship, pose, 'R', w)
        self._cache[key] = out
        return out

    def _contact_wrist_P(self, t, cs, clear):
        Dh = self.Dh_P
        W = self.palm_P_seed - Dh @ self.stP['palm_off']
        p = clone(self.P.clip_pose(self.shipP, t))
        set_fingers(p, mix_fingers(self.fP_open, self.fP_cup, cs))
        for _ in range(5):
            pose, _ = ik_arm(self.P, p, self.stP, 'R', W - P_OFF, Dh, self.pole_P)
            pts = skin_pts(self.P, pose, self.handP, P_OFF)
            err = clear - self.hfJ.clearance(pts)
            if abs(err) < 0.0012:
                break
            W = W + err * self.n_b
        return W

    def fn_J(self, t):
        key = ('J', round(float(t), 6))
        if key in self._cache:
            return self._cache[key]
        J = self.J
        ship = J.clip_pose(self.shipJ, t)
        if t <= self.t4 or t >= self.t40:
            out = ship
        elif t < self.t14:
            s = sstep(self.t4, 13.5 / FPS, t)
            C1 = 0.5 * (self.W4 + self.Wj14) + np.array([0.05, 0.50, -0.40])
            W = (1 - s) ** 2 * self.W4 + 2 * s * (1 - s) * C1 + s ** 2 * self.Wj14
            Dh = slerp3(self.Dh4, self.Dh_J, s)
            cs = sstep(self.t4 + 0.04, 13.5 / FPS, t) * (0.75 + 0.30 * self.press(t))
            pose, _ = self.solve_pose_J(t, W, Dh, cs)
            w = sstep(self.t4, self.t4 + 1 / FPS, t)
            out = blend_arm(J, self.shipJ4, pose, 'L', w)
        elif t <= self.t35:
            h = self.pat_h(t)
            cs = 0.75 + 0.30 * self.press(t)
            W = self.Wj35 + self.n_h * h
            out, _ = self.solve_pose_J(t, W, self.Dh_J, cs)
        else:
            s = sstep(self.t35, 39 / FPS, t)
            ship_w = jpos(J, ship, 'hand.L') + J_OFF
            arc = np.array([0.0, 0.08, -0.12]) * np.sin(np.pi * s)
            W = (1 - s) * self.Wj35 + s * ship_w + arc
            ship_Dh = wdel(J, ship)[J.jidx['hand.L']]
            k = sstep(self.t35, 38.5 / FPS, t)
            Dh = slerp3(self.Dh_J, ship_Dh, k)
            cs = 1.05 * (1.0 - k)
            pose, _ = self.solve_pose_J(t, W, Dh, cs)
            w = 1.0 - sstep(36 / FPS, self.t40, t)
            out = blend_arm(J, ship, pose, 'L', w)
        self._cache[key] = out
        return out


def bake(jpath=None, ppath=None):
    m = GropeModel()
    for out, fn in ((jpath or J_GLB, m.fn_J), (ppath or P_GLB, m.fn_P)):
        g = GLB(out)
        g.js['animations'] = [a for a in g.js.get('animations', []) if a.get('name') != CLIP]
        r = Rig(g)
        add_clip(g, r, CLIP, fn, DUR, fps=FPS)
        print('wrote', out, g.save(out), 'bytes')


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--bake' in args:
        i = args.index('--bake')
        outs = [a for a in args[i + 1:] if not a.startswith('--')]
        bake(*(outs[:2] if len(outs) >= 2 else (None, None)))
    else:
        m = GropeModel()
        print('Jeff shorts target', np.round(m.surf_b, 3), 'normal', np.round(m.n_b, 3))
        print('Patrick crown target', np.round(m.surf_h, 3), 'normal', np.round(m.n_h, 3))
        print('P contact wrist f14', np.round(m.Wc14, 3), ' J contact wrist f14', np.round(m.Wj14, 3))
        print('P palm off', np.round(m.stP['palm_off'], 4), 'J palm off', np.round(m.stJ['palm_off'], 4))
        print('P reach', round(m.stP['L1'] + m.stP['L2'], 3), 'J reach', round(m.stJ['L1'] + m.stJ['L2'], 3))
        for fr in (0, 6, 9, 12, 14, 18, 19, 22, 23, 26, 27, 30, 32, 35, 38, 40, 46):
            t = fr / FPS
            pj = m.fn_J(t); pp = m.fn_P(t)
            cj = m.hfP.clearance(skin_pts(m.J, pj, m.handJ, J_OFF))
            cp_ = m.hfJ.clearance(skin_pts(m.P, pp, m.handP, P_OFF))
            Wj = jpos(m.J, pj, 'hand.L') + J_OFF
            Sj = m.J.pose_world(pj)[m.J.jidx['upperarm.L']][:3, 3] + J_OFF
            missJ = np.linalg.norm(Wj - Sj) - (m.stJ['L1'] + m.stJ['L2'])
            print('f%02d P wrist %s clear %+.3f sq %.2f | J wrist %s clear %+.3f h %.3f reachJ %+.3f' % (
                fr, np.round(jpos(m.P, pp, 'hand.R') + P_OFF, 3), cp_, m.sq(t),
                np.round(Wj, 3), cj, m.pat_h(t), missJ))
        # seams vs the shipped clip at t=0 and t=DUR
        for tag, rig, clip, fn in (('J', m.J, m.shipJ, m.fn_J), ('P', m.P, m.shipP, m.fn_P)):
            s0 = rig.clip_pose(clip, 0.0); s1 = rig.clip_pose(clip, DUR)
            f0 = fn(0.0); f1 = fn(DUR)
            d0 = max(np.abs(f0['E'].get(k, I3) - s0['E'].get(k, I3)).max() for k in set(f0['E']) | set(s0['E']))
            d1 = max(np.abs(f1['E'].get(k, I3) - s1['E'].get(k, I3)).max() for k in set(f1['E']) | set(s1['E']))
            print('  %s seam max local-rot diff start %.2e end %.2e' % (tag, d0, d1))

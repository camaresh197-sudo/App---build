"""duo_grope_jp: Jeff reaches across and cups/grabs Patrick's crotch with his left hand (3 squeezes on hits 16/24/32).

The shipped clip was authored on the old bodies: on the current jeff_boss.glb/patrick.glb Jeff's hand hovers ~13 cm
in front of Patrick's crotch and never touches it.  Re-solve ONLY Jeff's left arm on the shipped body animation:
sample both shipped body poses, follow Patrick's posed crotch (hips-space rest point (0, 0.75, 0.16) + outward
normal), place Jeff's palm on it with fingers curled into a cup, and press ~1 cm in on the three squeeze beats.
Entry f8-f12 and release f36-f39 blend from/to the shipped arm pose so the crossfades stay unchanged.

    python3 tools/boss_duet/grope_jp.py                 # diagnostics, writes nothing
    python3 tools/boss_duet/grope_jp.py --bake [J.glb]  # Patrick's clip is unchanged
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import grope_pj as G
ROOT = G.ROOT
sys.path.insert(0, os.path.join(ROOT, 'tools', 'pillar_anims'))
from glb_io import GLB, Rig, Clip
from anims import clone
from bake import add_clip

CLIP = 'duo_grope_jp'
FPS = 30
N_FR = 48
DUR = N_FR / FPS
HITS = (16 / FPS, 24 / FPS, 32 / FPS)
J_OFF = G.J_OFF
P_OFF = G.P_OFF
CROTCH_REST = np.array([0.0, 0.75, 0.16])       # front of Patrick's crotch on the current patrick.glb, rest space
FRONT_REST = np.array([0.0, 0.0, 1.0])


def sstep(a, b, x):
    if b == a:
        return 1.0 if x >= b else 0.0
    u = min(max((x - a) / (b - a), 0.0), 1.0)
    return u * u * (3.0 - 2.0 * u)


class Model:
    def __init__(self):
        self.gj = GLB(G.J_GLB); self.J = Rig(self.gj)
        self.gp = GLB(G.P_GLB); self.P = Rig(self.gp)
        self.shipJ = Clip(self.J, next(a for a in self.gj.js['animations'] if a['name'] == CLIP))
        self.shipP = Clip(self.P, next(a for a in self.gp.js['animations'] if a['name'] == CLIP))
        self.stJ = G.arm_stat(self.J, 'L')
        self.handJ = G.hand_rest(self.J, 'L')
        self.soupP = G.Soup(self.gp)
        self.R0P = self.P.pose_world({})
        pn = G.unit(np.array([-0.856, -0.395, 0.333]))
        self.pnJ = G.unit(pn - float(pn @ self.stJ['d0h']) * self.stJ['d0h'])
        self.f_open = G.get_fingers(self.J, self.J.clip_pose(self.shipJ, 4 / FPS)['E'], 'L')
        self.f_cup = G.get_fingers(self.J, self.J.clip_pose(self.shipJ, 16 / FPS)['E'], 'L')
        self.pole = G.unit(np.array([0.20, -0.55, -0.80]))     # elbow down/back

    def sq(self, t):
        return max(G.pulse(t, h - 0.09, 0.09, 0.03, 0.10) for h in HITS)

    def target(self, t):
        pp = self.P.clip_pose(self.shipP, t)
        Mp = self.P.pose_world(pp)
        dP = Mp[self.P.jidx['hips']] @ np.linalg.inv(self.R0P[self.P.jidx['hips']])
        n = G.unit(dP[:3, :3] @ FRONT_REST)
        pt = dP.dot(np.append(CROTCH_REST, 1.0))[:3] + P_OFF
        return pt, n, pp

    def pose_J(self, t):
        ship = self.J.clip_pose(self.shipJ, t)
        pt, n, pp = self.target(t)
        f = G.unit(np.array([0.0, -1.0, 0.0]) - float(np.array([0.0, -1.0, 0.0]) @ n) * n)
        Dh = G.hand_delta(self.stJ, self.pnJ, f, -n)
        off = 0.066 - 0.013 * self.sq(t)                   # hand clears the cloth by 3 mm, presses 1 cm in on hits
        W = (pt - J_OFF) + n * off - Dh @ self.stJ['palm_off']
        p = clone(ship)
        G.set_fingers(p, self.f_cup)
        auth, miss = G.ik_arm(self.J, p, self.stJ, 'L', W, Dh, self.pole)
        if t <= 8 / FPS:
            return ship
        if t < 12 / FPS:
            w = sstep(8 / FPS, 12 / FPS, t)
            return G.blend_arm(self.J, ship, auth, 'L', w)
        if t <= 36 / FPS:
            return auth
        if t < 39 / FPS:
            w = 1.0 - sstep(36 / FPS, 39 / FPS, t)
            return G.blend_arm(self.J, ship, auth, 'L', w)
        return ship


def bake(jpath=None):
    m = Model()
    out = jpath or G.J_GLB
    g = GLB(out)
    g.js['animations'] = [a for a in g.js.get('animations', []) if a.get('name') != CLIP]
    r = Rig(g)
    add_clip(g, r, CLIP, m.pose_J, DUR, fps=FPS)
    print('wrote', out, g.save(out), 'bytes')


def diag():
    m = Model()
    print('J reach', round(m.stJ['L1'] + m.stJ['L2'], 3))
    for fr in range(0, N_FR + 1, 2):
        t = fr / FPS
        pj = m.pose_J(t)
        pt, n, pp = m.target(t)
        W = G.jpos(m.J, pj, 'hand.L') + J_OFF
        # crotch-local heightfield of Patrick's posed mesh (n -> +z)
        e1 = G.unit(np.array([1.0, 0.0, 0.0]) - n[0] * n)
        e2 = np.cross(n, e1)
        R = np.stack([e1, e2, n])
        tris = m.soupP.posed_tris(m.P, pp, P_OFF)
        tq = tuple(np.einsum('ij,nj->ni', R, A - pt) for A in tris)
        hf = G.HeightField(tq, 2, (-0.12, 0.12), (-0.12, 0.12), cell=0.002)
        hp = G.skin_pts(m.J, pj, m.handJ, J_OFF)
        cl = hf.clearance(np.einsum('ij,nj->ni', R, hp - pt))
        S = np.array(m.J.pose_world(pj)[m.J.jidx['upperarm.L']][:3, 3]) + J_OFF
        print('f%02d t%.2f wrist->tgt %.3f  hand clear %+.3f  reach miss %+.3f' % (
            fr, t, np.linalg.norm(W - pt), cl, np.linalg.norm(W - S) - (m.stJ['L1'] + m.stJ['L2'])))


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--bake' in args:
        i = args.index('--bake')
        outs = [a for a in args[i + 1:] if not a.startswith('--')]
        bake(*(outs[:1] if outs else (None,)))
    else:
        diag()

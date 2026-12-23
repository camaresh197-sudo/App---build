"""duo_groove clip fix: Patrick's right arm hung inward and swept through Jeff's left hip/thigh/chain every cycle.
Direct channel edit: rotate upperarm.R outward 25 deg about the character's rest-world Z axis on every key of duo_groove."""
import sys, os, subprocess, numpy as np
sys.path.insert(0, 'tools/pillar_anims')
from glb_io import GLB, Rig, Clip, qmat, qmul, qnorm, mat2q

DEG = 25.0
REV = 'c80d82a'  # the shipped patrick.glb before this fix (so re-running never rotates twice)
raw = subprocess.check_output(['git', 'show', REV + ':godot/hula/art/patrick.glb'])
base = os.path.join(os.environ.get('TEMP', '/tmp'), 'patrick_groove_base.glb'); open(base, 'wb').write(raw)
src = base; tmp = os.path.join(os.environ.get('TEMP', '/tmp'), 'patrick_groove_fix.glb'); out = os.path.join(os.environ.get('TEMP', '/tmp'), 'patrick_groove_fix_out.glb')
G = GLB(src); R = Rig(G)
an = next(a for a in G.js['animations'] if a.get('name') == 'duo_groove')
ns = {i: n.get('name') for i, n in enumerate(G.js['nodes'])}
k = R.jidx['upperarm.R']; p = R.jparent[k]
Wp = R.W0[p] if p >= 0 else np.eye(3)
a = np.radians(DEG); Rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
qd = mat2q(Wp.T @ Rz @ Wp)
for c in an['channels']:
    if ns[c['target']['node']] == 'upperarm.R' and c['target']['path'] == 'rotation':
        sp = an['samplers'][c['sampler']]
        tin = G.acc(sp['input']).astype(float).reshape(-1); outq = G.acc(sp['output']).astype(float).copy()
        outq = qnorm(qmul(qd[None, :], outq))
        sp['input'] = G.append_acc_f32(tin, 'SCALAR', minmax=True); sp['output'] = G.append_acc_f32(outq, 'VEC4')
        print('edited upperarm.R rotation keys', len(tin), 'angle', DEG)
G.save(tmp)
r = subprocess.run([sys.executable, 'tools/boss_duet/graft_anims.py', '--src', tmp, '--dst', base, '--out', out, '--anims', 'duo_groove'], capture_output=True, text=True)
print(r.stdout.strip()); print(r.stderr.strip()[:400])
if r.returncode != 0: sys.exit(1)
# verify FK hand position shift at f12
P2 = GLB(out); R2 = Rig(P2)
C = Clip(R2, next(x for x in P2.js['animations'] if x['name'] == 'duo_groove'))
ch = C.sample(12/30.0)
M = R2.local_to_world(np.array([ch.get((k,'translation'), R2.rest_t[k]) for k in range(R2.J)]), np.array([ch.get((k,'rotation'), R2.rest_r[k]) for k in range(R2.J)]))
for n in ('hand.R','middle_3.R','forearm.R'):
    print(n, 'new world xyz', np.round(M[R2.jidx[n]][:3,3],3))

open('godot/hula/art/patrick.glb', 'wb').write(open(out, 'rb').read())
print('installed patrick.glb')

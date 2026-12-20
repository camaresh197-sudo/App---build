"""Bake an evaluated pose function into a new glTF animation appended to a GLB (existing data untouched)."""
import numpy as np
from glb_io import *


def eval_clip(rig, fn, dur, fps=30):
    n = int(round(dur * fps))
    times = np.array([dur * i / n for i in range(n + 1)])
    trans = np.zeros((n + 1, rig.J, 3)); rot = np.zeros((n + 1, rig.J, 4))
    for i, t in enumerate(times):
        tr, ro = rig.pose_to_local(fn(float(t)))
        trans[i] = tr; rot[i] = ro
    rot /= np.linalg.norm(rot, axis=2, keepdims=True)
    for i in range(1, n + 1):
        d = np.sum(rot[i - 1] * rot[i], axis=1)
        rot[i] *= np.where(d < 0, -1.0, 1.0)[:, None]
    return times, trans, rot


def add_clip(glb, rig, name, fn, dur, fps=30, trans_tol=2e-5, rot_tol=2e-6, verbose=True):
    """append animation `name`; fn(t)->pose, evaluated on a uniform fps grid of n+1 keys (t=dur*i/n)."""
    assert all(a.get('name') != name for a in glb.js.get('animations', [])), 'clip exists: ' + name
    times, trans, rot = eval_clip(rig, fn, dur, fps)
    n = len(times) - 1
    acc_lin = glb.append_acc_f32(times, 'SCALAR', minmax=True)
    acc_step = glb.append_acc_f32(np.array([0.0, dur]), 'SCALAR', minmax=True)
    channels = []; samplers = []; moved = []
    for slot in range(rig.J):
        for path in ('translation', 'rotation', 'scale'):
            if path == 'translation':
                v = trans[:, slot]; rest = rig.rest_t[slot]; typ = 'VEC3'
                var = float(np.abs(v - v[0]).max()) > trans_tol
                const = v[0]
            elif path == 'rotation':
                v = rot[:, slot]; rest = rig.rest_r[slot]; typ = 'VEC4'
                # angular variation: 1 - |dot(q_i, q_0)|
                d = 1.0 - np.abs(np.sum(v * v[0], axis=1))
                var = float(d.max()) > rot_tol
                # constant value, sign-matched to rest for tidiness
                const = v[0] if np.dot(v[0], rest) >= 0 else -v[0]
            else:
                v = None; rest = rig.rest_s[slot]; typ = 'VEC3'; var = False; const = rest.copy()
            if var:
                out = glb.append_acc_f32(v, typ); inp = acc_lin; interp = 'LINEAR'
                moved.append(rig.jname[slot] + '.' + path[0])
            else:
                out = glb.append_acc_f32(np.stack([const, const]), typ); inp = acc_step; interp = 'STEP'
            samplers.append({'input': inp, 'output': out, 'interpolation': interp})
            channels.append({'sampler': len(samplers) - 1, 'target': {'node': rig.joints[slot], 'path': path}})
    glb.js.setdefault('animations', []).append({'name': name, 'channels': channels, 'samplers': samplers})
    if verbose:
        print('ADDED %-16s dur %.4fs keys %d moving %d: %s' % (name, dur, n + 1, len(moved), ' '.join(moved)))
    return moved

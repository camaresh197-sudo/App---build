"""Minimal glTF-binary (GLB) reader + animation appender for jeff_boss.glb, plus FK/IK helpers.

Pure Python (json + struct + numpy).  Nothing here touches existing bytes: new bufferViews / accessors
are appended after the last BIN byte (4-byte aligned) and new entries are appended to `animations`.
"""
import json
import struct
import numpy as np

# ----------------------------------------------------------------------------- quaternion / matrix helpers
# quaternions are (x, y, z, w) like glTF


def qmul(a, b):
    a = np.asarray(a, float); b = np.asarray(b, float)
    ax, ay, az, aw = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    bx, by, bz, bw = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz], -1)


def qconj(q):
    q = np.asarray(q, float)
    return np.stack([-q[..., 0], -q[..., 1], -q[..., 2], q[..., 3]], -1)


def qnorm(q):
    q = np.asarray(q, float)
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def qrot(q, v):
    """rotate vector(s) v by quaternion q"""
    q = np.asarray(q, float); v = np.asarray(v, float)
    u = q[..., :3]; w = q[..., 3:4]
    t = 2 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def qmat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def mat2q(R):
    """3x3 rotation matrix -> (x, y, z, w)"""
    R = np.asarray(R, float)
    t = np.trace(R)
    if t > 0:
        s = np.sqrt(t + 1.0) * 2
        w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s
        y = (R[0, 2] - R[2, 0]) / s
        z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s
        y = (R[0, 1] + R[1, 0]) / s
        z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s
        y = 0.25 * s
        z = (R[1, 2] + R[2, 1]) / s
    else:
        s = np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s
        y = (R[1, 2] + R[2, 1]) / s
        z = 0.25 * s
    return qnorm(np.array([x, y, z, w]))


def qslerp(a, b, t):
    a = np.asarray(a, float); b = np.asarray(b, float)
    d = float(np.dot(a, b))
    if d < 0:
        b = -b; d = -d
    if d > 0.9995:
        return qnorm(a + t * (b - a))
    th = np.arccos(np.clip(d, -1, 1)); s = np.sin(th)
    return (np.sin((1 - t) * th) / s) * a + (np.sin(t * th) / s) * b


def rot_axis(axis, deg):
    """3x3 rotation about a character-space axis ('x','y','z' or vector), degrees"""
    ax = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}.get(axis, axis) if isinstance(axis, str) else axis
    ax = np.asarray(ax, float); ax = ax / np.linalg.norm(ax)
    a = np.radians(deg) * 0.5
    return qmat(np.array([ax[0] * np.sin(a), ax[1] * np.sin(a), ax[2] * np.sin(a), np.cos(a)]))


def rx(deg): return rot_axis('x', deg)
def ry(deg): return rot_axis('y', deg)
def rz(deg): return rot_axis('z', deg)


def rsw(deg, axis):
    """rotation about a world/character axis given as 3-vector"""
    return rot_axis(np.asarray(axis, float), deg)


def short_arc(v_from, v_to):
    """3x3 rotation taking unit vector v_from to v_to (shortest arc)"""
    a = np.asarray(v_from, float); a = a / np.linalg.norm(a)
    b = np.asarray(v_to, float); b = b / np.linalg.norm(b)
    c = np.cross(a, b); s = np.linalg.norm(c); d = float(np.dot(a, b))
    if s < 1e-9:
        if d > 0:
            return np.eye(3)
        # 180 deg: any perpendicular axis
        p = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
        ax = np.cross(a, p); ax /= np.linalg.norm(ax)
        return 2 * np.outer(ax, ax) - np.eye(3)
    q = np.array([c[0], c[1], c[2], 1 + d]); q /= np.linalg.norm(q)
    return qmat(q)


def mat_slerp(A, B, t):
    return qmat(qslerp(mat2q(A), mat2q(B), t))


def m3(M):
    """accept 3x3 numpy or quaternion, return 3x3"""
    M = np.asarray(M, float)
    if M.shape == (4,):
        return qmat(M)
    return M


# ----------------------------------------------------------------------------- GLB container


class GLB:
    def __init__(self, path):
        d = open(path, 'rb').read()
        self.path = path
        magic, ver, ln = struct.unpack_from('<4sII', d, 0)
        assert magic == b'glTF' and ver == 2 and ln == len(d), (magic, ver, ln, len(d))
        off = 12
        jlen, jtyp = struct.unpack_from('<II', d, off); off += 8
        assert jtyp == 0x4E4F534A
        self.js = json.loads(d[off:off + jlen]); off += jlen
        blen, btyp = struct.unpack_from('<II', d, off); off += 8
        assert btyp == 0x004E4942
        self.bin = bytearray(d[off:off + blen])
        assert len(self.js['buffers']) == 1
        self._cache = {}

    # -- accessors ------------------------------------------------------------
    _CT = {5120: 'i1', 5121: 'u1', 5122: 'i2', 5123: 'u2', 5125: 'u4', 5126: 'f4'}
    _NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}

    def acc(self, i):
        if i in self._cache:
            return self._cache[i]
        a = self.js['accessors'][i]
        bv = self.js['bufferViews'][a['bufferView']]
        ct = np.dtype('<' + self._CT[a['componentType']])
        n = self._NC[a['type']]
        start = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        stride = bv.get('byteStride', 0)
        if stride and stride != n * ct.itemsize:
            out = np.zeros((a['count'], n), dtype=ct)
            for k in range(a['count']):
                out[k] = np.frombuffer(self.bin, dtype=ct, count=n, offset=start + k * stride)
        else:
            out = np.frombuffer(self.bin, dtype=ct, count=a['count'] * n, offset=start).reshape(a['count'], n).copy()
        if a.get('normalized'):
            out = out.astype(float) / {'u1': 255.0, 'u2': 65535.0, 'i1': 127.0, 'i2': 32767.0}[self._CT[a['componentType']]]
        self._cache[i] = out
        return out

    # -- append ----------------------------------------------------------------
    def append_view(self, data, target=None):
        """append bytes to BIN (4-byte aligned), return new bufferView index"""
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin)
        self.bin += data
        bv = {'buffer': 0, 'byteLength': len(data), 'byteOffset': off}
        if target is not None:
            bv['target'] = target
        self.js['bufferViews'].append(bv)
        return len(self.js['bufferViews']) - 1

    def append_acc_f32(self, arr, typ, minmax=False):
        arr = np.ascontiguousarray(np.asarray(arr, dtype='<f4'))
        n = self._NC[typ]
        assert arr.size % n == 0, (arr.shape, typ)
        flat = arr.reshape(-1, n)
        bv = self.append_view(flat.tobytes())
        a = {'bufferView': bv, 'componentType': 5126, 'count': int(flat.shape[0]), 'type': typ}
        if minmax:
            a['min'] = [float(x) for x in flat.min(axis=0)]
            a['max'] = [float(x) for x in flat.max(axis=0)]
        self.js['accessors'].append(a)
        return len(self.js['accessors']) - 1

    def save(self, path):
        js = dict(self.js)
        js['buffers'] = [{'byteLength': len(self.bin)}]
        jb = json.dumps(js, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
        while len(jb) % 4:
            jb += b' '
        b = bytes(self.bin)
        while len(b) % 4:
            b += b'\x00'
        total = 12 + 8 + len(jb) + 8 + len(b)
        with open(path, 'wb') as f:
            f.write(struct.pack('<4sII', b'glTF', 2, total))
            f.write(struct.pack('<II', len(jb), 0x4E4F534A)); f.write(jb)
            f.write(struct.pack('<II', len(b), 0x004E4942)); f.write(b)
        return total


# ----------------------------------------------------------------------------- rig + clips

REST = {'translation': np.array([0., 0., 0.]), 'rotation': np.array([0., 0., 0., 1.]), 'scale': np.array([1., 1., 1.])}


class Rig:
    def __init__(self, glb):
        self.glb = glb
        js = glb.js
        self.nodes = js['nodes']
        self.names = [n.get('name', '') for n in self.nodes]
        self.idx = {nm: i for i, nm in enumerate(self.names)}
        self.parent = {}
        for i, n in enumerate(self.nodes):
            for c in n.get('children', []):
                self.parent[c] = i
        self.skin = js['skins'][0]
        self.joints = list(self.skin['joints'])                # joint list order (IBM order)
        self.J = len(self.joints)
        self.jname = [self.names[j] for j in self.joints]
        self.jidx = {nm: k for k, nm in enumerate(self.jname)}  # joint slot
        self.rest_t = np.array([self.nodes[j].get('translation', [0, 0, 0]) for j in self.joints], float)
        self.rest_r = np.array([self.nodes[j].get('rotation', [0, 0, 0, 1]) for j in self.joints], float)
        self.rest_s = np.array([self.nodes[j].get('scale', [1, 1, 1]) for j in self.joints], float)
        self.jparent = []
        for j in self.joints:
            p = self.parent.get(j)
            self.jparent.append(self.jidx.get(self.names[p], -1) if p is not None else -1)
        # joints are not guaranteed parent-first in the skin list (fluid.py appends chest_up/finger bones at the end):
        # FK must run in parent-before-child order, not skin order
        self.order = []
        def _walk(k):
            p = self.jparent[k]
            if p >= 0 and p not in self.order:
                _walk(p)
            if k not in self.order:
                self.order.append(k)
        for k in range(self.J):
            _walk(k)
        # rest world rotation & position of each joint
        self.W0 = np.zeros((self.J, 3, 3)); self.P0 = np.zeros((self.J, 3))
        for k in self.order:
            R = qmat(self.rest_r[k]); p = self.jparent[k]
            if p < 0:
                self.W0[k] = R; self.P0[k] = self.rest_t[k]
            else:
                self.W0[k] = self.W0[p] @ R
                self.P0[k] = self.P0[p] + self.W0[p] @ self.rest_t[k]
        ibm = glb.acc(self.skin['inverseBindMatrices']).astype(float).reshape(-1, 4, 4)
        self.ibm = np.transpose(ibm, (0, 2, 1))                # column-major -> row-major (n,4,4)
        self._load_meshes()

    def ki(self, name):
        return self.jidx[name]

    def _load_meshes(self):
        """collect skinned vertices for floor/bounds checks (each primitive's POSITION, JOINTS_0, WEIGHTS_0)"""
        glb = self.glb
        self.parts = []
        for i, n in enumerate(self.nodes):
            if 'mesh' not in n or 'skin' not in n:
                continue
            m = glb.js['meshes'][n['mesh']]
            nm = m.get('name', str(i))
            if 'hair' in nm or 'drool' in nm or 'lash' in nm:
                continue                                        # bulky / irrelevant for floor contact
            for pr in m['primitives']:
                at = pr['attributes']
                if 'JOINTS_0' not in at or 'WEIGHTS_0' not in at:
                    continue
                pos = glb.acc(at['POSITION']).astype(float)
                jn = glb.acc(at['JOINTS_0']).astype(int)
                wt = glb.acc(at['WEIGHTS_0']).astype(float)
                if wt.max() > 2.0:
                    wt = wt / 255.0
                self.parts.append((nm, pos, jn, wt))

    # -- forward kinematics on local channels -----------------------------------
    def local_to_world(self, trans, rot, scale=None):
        """trans (J,3) local translations, rot (J,4) local quats -> joint world mats (J,4,4)"""
        J = self.J
        if scale is None:
            scale = self.rest_s
        M = np.zeros((J, 4, 4)); M[:, 3, 3] = 1
        for k in self.order:
            R = qmat(rot[k]) * scale[k]
            M[k, :3, :3] = R; M[k, :3, 3] = trans[k]
            p = self.jparent[k]
            if p >= 0:
                M[k] = M[p] @ M[k]
        return M

    def world_deltas(self, rot):
        """D[k] = world rotation delta of joint k relative to rest (3x3), from local quats (J,4)"""
        J = self.J
        D = np.zeros((J, 3, 3))
        for k in self.order:
            R = qmat(rot[k]); p = self.jparent[k]
            W = R if p < 0 else D[p] @ self.W0[p] @ R  # W = D * W0  ->  D = W * W0^T
            D[k] = W @ self.W0[k].T
        return D

    # -- pose (E-system) -> local channel arrays --------------------------------
    def pose_to_local(self, pose):
        """pose = {'root': (3,), 'hips_t': (3,), 'E': {name: 3x3|quat}} -> trans (J,3), rot (J,4)"""
        J = self.J
        E = {self.jidx[k]: m3(v) for k, v in pose.get('E', {}).items()}
        trans = self.rest_t.copy()
        root = np.asarray(pose.get('root', (0, 0, 0)), float)
        hips_t = np.asarray(pose.get('hips_t', (0, 0, 0)), float)
        rk = self.jidx['Root']; hk = self.jidx['hips']
        trans[rk] = self.rest_t[rk] + root
        trans[hk] = self.rest_t[hk] + hips_t
        rot = self.rest_r.copy()
        D = np.zeros((J, 3, 3))
        for k in self.order:
            p = self.jparent[k]
            Ek = E.get(k, np.eye(3))
            Wp = np.eye(3) if p < 0 else self.W0[p]
            rot[k] = mat2q(Wp.T @ Ek @ Wp @ qmat(self.rest_r[k]))
            D[k] = Ek if p < 0 else D[p] @ Ek
        return trans, rot

    def pose_world(self, pose):
        trans, rot = self.pose_to_local(pose)
        return self.local_to_world(trans, rot)

    # -- pose <-> clip sampling --------------------------------------------------
    def clip_pose(self, clip, t):
        """sample an existing clip at time t -> pose dict (E-space) + raw channels"""
        ch = clip.sample(t)
        J = self.J
        rot = np.array([ch.get((k, 'rotation'), self.rest_r[k]) for k in range(J)])
        trans = np.array([ch.get((k, 'translation'), self.rest_t[k]) for k in range(J)])
        D = self.world_deltas(rot)
        E = {}
        for k in range(J):
            p = self.jparent[k]
            Ek = D[k] if p < 0 else D[p].T @ D[k]
            Ek = mat2q(Ek)
            if abs(abs(Ek[3]) - 1) > 1e-6:
                E[self.jname[k]] = qmat(Ek)
        rk = self.jidx['Root']; hk = self.jidx['hips']
        return {'root': trans[rk] - self.rest_t[rk], 'hips_t': trans[hk] - self.rest_t[hk], 'E': E}

    def skin_bounds(self, pose, parts=None):
        """skinned mesh bounds (min/max xyz) for a pose, using a decimated subset of vertices"""
        M = self.pose_world(pose)
        A = np.einsum('kij,kjl->kil', M, self.ibm)             # (J,4,4) skin matrices
        lo = np.array([1e9] * 3); hi = -lo
        for nm, pos, jn, wt in (parts if parts is not None else self.parts):
            sel = self._sub.get(nm) if hasattr(self, '_sub') else None
            p = pos; j = jn; w = wt
            if sel is not None:
                p = p[sel]; j = j[sel]; w = w[sel]
            ph = np.concatenate([p, np.ones((len(p), 1))], 1)   # (n,4)
            out = np.zeros((len(p), 4))
            for c in range(4):
                wc = w[:, c]
                m = wc > 1e-6
                if not m.any():
                    continue
                Aj = A[j[m, c]]                                  # (m,4,4)
                out[m] += wc[m, None] * np.einsum('mij,mj->mi', Aj, ph[m])
            lo = np.minimum(lo, out[:, :3].min(0)); hi = np.maximum(hi, out[:, :3].max(0))
        return lo, hi

    def prep_bounds(self, stride=7):
        self._sub = {}
        for nm, pos, jn, wt in self.parts:
            self._sub[nm] = np.arange(0, len(pos), stride)


class Clip:
    """an existing glTF animation, sampled per joint slot"""

    def __init__(self, rig, anim):
        self.rig = rig; self.anim = anim; self.name = anim.get('name', '')
        self.ch = {}
        for c in anim['channels']:
            t = c['target']; j = rig.jidx[rig.names[t['node']]]
            s = anim['samplers'][c['sampler']]
            ti = rig.glb.acc(s['input']).ravel().astype(float)
            vo = rig.glb.acc(s['output']).astype(float)
            self.ch[(j, t['path'])] = (ti, vo, s.get('interpolation', 'LINEAR'))
        self.dur = max(float(v[0][-1]) for v in self.ch.values())

    def sample(self, t):
        out = {}
        for (j, path), (ti, vo, interp) in self.ch.items():
            if len(ti) == 1 or t <= ti[0]:
                v = vo[0]
            elif t >= ti[-1]:
                v = vo[-1]
            else:
                k = int(np.searchsorted(ti, t, side='right')) - 1
                if interp == 'STEP':
                    v = vo[k]
                else:
                    f = (t - ti[k]) / (ti[k + 1] - ti[k])
                    if path == 'rotation':
                        v = qslerp(vo[k], vo[k + 1], f)
                    else:
                        v = vo[k] * (1 - f) + vo[k + 1] * f
            out[(j, path)] = np.asarray(v, float)
        return out


def load_rig(path):
    glb = GLB(path)
    rig = Rig(glb)
    clips = {}
    for a in glb.js.get('animations', []):
        c = Clip(rig, a)
        clips[c.name] = c
    return glb, rig, clips

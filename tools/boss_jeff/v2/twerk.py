"""Jeff's twerk, authored (fluid.py calls pose() for the clip "twerk"; springs and dangles are added there). Beats of 0.42 s, b = 0 when he lands:
jump-turn to face away and land in a squat, hands on his knees | b 0-2 four big pumps on the half beats | b 2-3 cheek to cheek, side to side | b 3-4 drops low and
rolls back up, his right hand swinging wide | b 4 slaps his own right cheek on a last pump | jump-turn back to the front. Butt up and out = the accent of every pump."""
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.interpolate import PchipInterpolator
PALM, BACK, ALONG, OUT, FWD, IN, DOWN = .12, .09, .04, .9, .6, 0., .8                   # hand on the knee, see below
SN, SF, SO, SD = (-.35, -.8, -1), (.75, -.6, .2), (-.02, -.05, 0), .10                 # the slap, hip axes at rest: way out of the cheek, way the fingers point, shift, palm off the bone
B = .42; LAND = .378; FR = 77                                                          # 77 frames at 30 = 2.533 s; the slap is at LAND + 4 * B = 2.058 s
A = np.array; ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def frame(d, p):
    """rotation matrices with column 0 = d, column 1 = the part of p across d"""
    d = unit(d); p = unit(p - (p * d).sum(-1, keepdims=True) * d); return np.stack([d, p, np.cross(d, p)], -1)


def pose(I, RQ, RT, ORD, PAR, grest, fk):
    t = np.arange(FR) / 30.; b = (t - LAND) / B; bt = lambda x: LAND + x * B
    K = lambda *kv: PchipInterpolator([k for k, _ in kv], [v for _, v in kv], extrapolate=False)(np.clip(t, kv[0][0], kv[-1][0]))
    G0 = {i: grest(i) for i in ORD}; T = FR; one = np.ones(T); X, Y, Z = np.eye(3)
    yaw = np.radians(K((0, 0), (.10, -14), (.35, 188), (.52, 180), (bt(4.2), 180), (bt(4.36), 170), (bt(4.95), 370), (bt(5.13), 360))); W = R.from_rotvec(np.outer(yaw, Y))
    # envelopes of the three sections and the pumps (accent at every half beat)
    cs = lambda per, ph=0.: (np.cos(2 * np.pi * (b - ph) / per) + .28 * np.cos(4 * np.pi * (b - ph) / per)) / 1.28
    ea = ss(-.12, .02, b) * ss(2.15, 1.85, b); eb = ss(1.85, 2.15, b) * ss(3.12, 2.92, b); ec = ss(3.3, 3.5, b) * ss(4.35, 4.15, b)
    pump = cs(.5) * (ea + .35 * eb + 1.15 * ec); side = np.cos(2 * np.pi * (b - 2)) * eb
    sq = K((0, 0), (.11, .35), (.24, .15), (LAND, 1), (bt(4.2), 1), (bt(4.62), .1), (bt(5.0), .5), (bt(5.13), .3))                # how much he is in the squat pose
    air = lambda a, c: np.where((t > a) & (t < c), 4 * (t - a) * (c - t) / (c - a) ** 2, 0); hop = air(.10, .36); hop2 = air(bt(4.36), bt(4.96))
    hy = K((0, 0), (.10, -.11), (.24, .03), (.34, -.12), (LAND + .04, -.27), (bt(.3), -.215), (bt(1.9), -.215), (bt(2.2), -.185), (bt(2.9), -.20), (bt(3.42), -.37), (bt(3.8), -.23), (bt(4.12), -.24), (bt(4.3), -.29), (bt(4.6), .02), (bt(4.96), -.14), (bt(5.13), -.05))
    hp = np.stack([.075 * side, hy + .050 * pump + .02 * np.abs(side) + .10 * hop + .10 * hop2, -.14 * sq - .050 * pump], 1)                   # hips from the spot between his feet, his own axes
    pit = np.radians(46 * sq + 23 * pump); rol = np.radians(-15 * side); hr = W * R.from_rotvec(np.outer(one, Y) * np.radians(9 * side)[:, None]) * R.from_rotvec(np.outer(rol, Z)) * R.from_rotvec(np.outer(pit, X))
    look = np.radians(K((0, 0), (.2, 30), (LAND, 62), (bt(1.8), 66), (bt(2.35), -64), (bt(3.0), -60), (bt(3.5), 30), (bt(3.9), -66), (bt(4.3), -40), (bt(4.7), 0), (bt(5.13), 0)))    # over the shoulder at the crowd
    L = {i: R.from_quat(np.tile(RQ[i].as_quat(), (T, 1))) for i in ORD}; P = {i: np.tile(RT[i], (T, 1)) for i in ORD}; g = {}
    def setg(n, r): i = I[n]; L[i] = (g[PAR[i]].inv() * r) if PAR[i] in g else r; g[i] = r
    for i in ORD:
        if i == I["hips"]: break
        g[i] = L[i] if i not in PAR else g[PAR[i]] * L[i]
    base = G0[I["hips"]][1]; hw = W.apply(hp) + base; pr = g[PAR[I["hips"]]]; P[I["hips"]] = pr.inv().apply(hw - A(grest(PAR[I["hips"]])[1])); setg("hips", hr * G0[I["hips"]][0])
    up = lambda pd, ty, tz=0.: W * R.from_rotvec(np.outer(np.radians(ty) if np.ndim(ty) else one * np.radians(ty), Y)) * R.from_rotvec(np.outer(np.radians(tz) if np.ndim(tz) else one * np.radians(tz), Z)) * R.from_rotvec(np.outer(np.radians(pd), X))
    ld = np.degrees(look); rd = np.degrees(rol)                                                                          # his chest stays quiet over the busy hips
    for n, a, y_, k in (("spine", 40 * sq + 5 * pump, .10, .45), ("chest", 36 * sq + 1.5 * pump, .24, -.15), ("chest_up", 32 * sq, .34, -.2), ("neck", 16 * sq, .62, 0), ("head", -4 * sq - 5 * np.abs(pump), 1.12, .25)): setg(n, up(a, y_ * ld, k * rd) * G0[I[n]][0])
    gp = lambda: fk(L, P)[1]
    def two(a, m, e, tgt, pole):
        """bones a, m so that joint e lands on tgt, bending toward pole"""
        a, m, e = I[a], I[m], I[e]; p0 = gp()[a]; l1, l2 = np.linalg.norm(G0[m][1] - G0[a][1]), np.linalg.norm(G0[e][1] - G0[m][1]); v = tgt - p0; D = np.clip(np.linalg.norm(v, axis=1), .2, (l1 + l2) * .995); u = unit(v)
        q = unit(pole - (pole * u).sum(1, keepdims=True) * u); c = np.clip((l1 ** 2 + D ** 2 - l2 ** 2) / (2 * l1 * D), -1, 1); k = p0 + u * (l1 * c)[:, None] + q * (l1 * np.sqrt(1 - c * c))[:, None]; end = p0 + u * D[:, None]
        r0 = (Z if G0[a][1][1] < 1.2 else -Z)[None]
        for i, d, s0, s1 in ((a, k - p0, G0[a][1], G0[m][1]), (m, end - k, G0[m][1], G0[e][1])):
            r = R.from_matrix(frame(d, pole) @ np.swapaxes(frame((s1 - s0)[None], r0), 1, 2)) * G0[i][0]; pa = fk(L, P)[0][PAR[i]]; L[i] = pa.inv() * r; g[i] = r
        return k
    kn = {}
    for q, sx in (("L", 1), ("R", -1)):
        wide = .12 + .15 * ss(.05, .5, sq); f = A([0, G0[I["foot." + q]][1][1], G0[I["foot." + q]][1][2]]); lift = .16 * hop + .15 * hop2 + .012 * np.maximum(0, -sx * side)
        tg = W.apply(np.stack([sx * wide, f[1] + lift, f[2] + 0 * t], 1)); toe = np.radians(sx * 24 * ss(0, .6, sq)); knee = .55 + .16 * pump
        kn[q] = two("thigh." + q, "shin." + q, "foot." + q, tg, W.apply(np.stack([sx * knee, 0 * t, one], 1))); i = I["foot." + q]; L[i] = fk(L, P)[0][PAR[i]].inv() * (W * R.from_rotvec(np.outer(toe, Y)) * R.from_rotvec(np.outer(np.radians(30) * (hop + hop2), X)) * G0[i][0])
    gl = fk(L, P); hq = gl[0][I["hips"]] * G0[I["hips"]][0].inv(); ch0 = G0[I["glute.R"]][1] - G0[I["hips"]][1]
    # the slap: palm (not wrist) on the fullest part of his right cheek, fingers across it toward the middle and a little down
    sn = unit(hq.apply(A(SN))); sf = hq.apply(A(SF)); sf = unit(sf - (sf * sn).sum(1, keepdims=True) * sn); cheek = gl[1][I["hips"]] + hq.apply(ch0 + A(SO)) + sn * SD - sf * BACK
    for q, sx in (("L", 1), ("R", -1)):
        side_ = W.apply(np.stack([sx * .62 * one, 1.02 + .0 * t, .12 * one], 1)); fly = W.apply(np.stack([sx * .74 * one, 1.42 + .1 * t * 0, .05 * one], 1))
        # palm flat on top of the thigh just above the knee, fingers over the kneecap (PALM = height of the wrist over the thigh bone, BACK = palm centre to wrist)
        th = unit(kn[q] - gl[1][I["thigh." + q]]); ow = W.apply(np.outer(one, X * sx)); n = np.outer(one, Y) + OUT * ow; n = unit(n - (n * th).sum(1, keepdims=True) * th); fd = th * FWD - ow * IN - np.outer(one, Y) * DOWN; fd = unit(fd - (fd * n).sum(1, keepdims=True) * n)
        h0 = G0[I["hand." + q]][1]; f0 = G0[I["middle.1." + q]][1] - h0; n0 = np.cross(f0, G0[I["index.1." + q]][1] - G0[I["pinky.1." + q]][1]); n0 = n0 * -np.sign(n0[0] * sx)
        flat = R.from_matrix(frame(fd, -n) @ np.swapaxes(frame(f0[None], n0[None]), 1, 2)) * G0[I["hand." + q]][0]; knee = kn[q] - th * ALONG + n * PALM - fd * BACK
        on = ss(.22, LAND, t) * ss(bt(4.42), bt(4.2), t); air_ = np.maximum(hop, hop2)[:, None]; stand = side_ * (1 - air_) + fly * air_; tg = stand * (1 - on[:, None]) + knee * on[:, None]; pole = W.apply(np.stack([sx * .9 * one, .15 * one, -.55 * one], 1))
        if q == "R":                                                                                                # the slap: off the knee, out wide, down onto the cheek, bounce off
            o = ss(3.05, 3.3, b) * ss(4.75, 4.4, b); h = np.stack([np.interp(b, [3.0, 3.35, 3.7, 3.88, 4.0, 4.05, 4.25, 4.6], v) for v in ([-.40, -.75, -.80, -.62, 0, 0, 0, 0], [.62, .95, 1.28, 1.05, 0, 0, 0, 0], [.15, .10, -.22, -.42, 0, 0, 0, 0])], 1); near = np.interp(b, [3.86, 4.0, 4.05, 4.2], [0, 1, 1, .0]) * (b > 3.7)
            out = np.stack([-.78 + 0 * t, 1.0 + 0 * t, -.38 + 0 * t], 1); h = np.where((b > 4.0)[:, None], out, h); h = np.where(((b > 3.88) & (b <= 4.0))[:, None], A([-.62, 1.05, -.42]), h); sl = W.apply(h) * (1 - near[:, None]) + cheek * near[:, None]; tg = tg * (1 - o[:, None]) + sl * o[:, None]
        two("upperarm." + q, "forearm." + q, "hand." + q, tg, pole); i = I["hand." + q]; pa = fk(L, P)[0][PAR[i]]; rest_ = pa.inv() * flat; L[i] = RQ[i] * R.from_rotvec((RQ[i].inv() * rest_).as_rotvec() * (on * (1 if q == "L" else ss(3.3, 3.0, b)))[:, None])
        if q == "R":
            sr = pa.inv() * R.from_matrix(frame(sf, -sn) @ np.swapaxes(frame(f0[None], n0[None]), 1, 2)) * G0[i][0]; w = np.interp(b, [3.55, 3.86, 4.08, 4.4], [0, 1, 1, 0]); L[i] = L[i] * R.from_rotvec((L[i].inv() * sr).as_rotvec() * w[:, None])
    # the cape thrown over his left shoulder, hanging down that side, so the crowd sees what he is doing
    c = ss(.16, .42, t) * ss(bt(4.95), bt(4.45), t); r0 = -Z[None]
    for n, d, nrm in (("cape.0", (.95, -.05, .30), (.05, .9, -.42)), ("cape.1", (.42, -.90, .10), (.9, .42, 0)), ("cape.2", (.06, -1., .03 ), (1, .06, 0))):
        i = I[n]; sw = .10 * np.roll(pump, 3)[:, None] * A([1, 0, .3]); r = R.from_matrix(frame(W.apply(A(d) + sw), W.apply(np.tile(A(nrm, float), (T, 1)))) @ np.swapaxes(frame(G0[i][0].apply(Y)[None], r0), 1, 2)) * G0[i][0]; pa = fk(L, P)[0][PAR[i]]
        L[i] = L[i] * R.from_rotvec((L[i].inv() * (pa.inv() * r)).as_rotvec() * c[:, None])
    return t, L, P

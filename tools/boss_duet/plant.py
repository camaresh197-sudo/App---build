"""Foot planting for the boss rigs (Wren v41), imported by build_duet.py.

User: "I want Jeff and Patrick to have more fluid movements. During a lot of the dance moves they don't really move their
legs, they just lean a direction and their feet lift."

Why: every pose is FK (bone rotations), and Root's height is then baked so the lowest vertex touches the floor. Leaning
the hips swings both straight legs rigidly, so one foot floats and no knee ever bends. This pass keeps everything above
the hips as posed and re-solves the legs: a foot near the floor is planted (sole on the floor, or on its ball with the
heel up where FK pops it, toes where FK points them, the ball held still while it is down), Root comes down just enough
for the planted legs to reach (knees soft, never locked; a leg that needs more rises onto its ball first), and an
analytic two-bone IK puts the knee over the toes. The hips then sway over feet that stay put: weight shift instead of a
lean. Feet the pose lifts on purpose (a step lifted 15 cm, a jump, a kneel, a fall) keep their FK.

All maths is in armature space (Z up, the characters face -Y); the rig objects only carry a location, the floor is z 0.
Per frame it reads the evaluated FK pose once and computes every leg bone's new basis directly (no depsgraph update per
bone). plant_pose() plants the pose currently applied; plant_action() plants every frame of an action (feet anchored,
with a short step, one foot at a time, when the hip moves out of comfortable reach of its anchor or the foot turns on it)
and keys the result on every frame.
"""
import math
from mathutils import Vector, Matrix, Quaternion

LIFT_T = 0.12       # a foot whose lowest sole point is more than this above the floor is lifted on purpose. Measured on
                    # every duet and solo action: the leaning feet float 1-10 cm (the old dance's popped knee 10 cm, woe 8,
                    # hipbump 7); deliberate lifts (walk, the choreo v1 loops' steps at 15 cm, jumps, falls) go higher
AIR_T = 0.04        # both feet higher than this: airborne (a jump with the action's own lift), legs left as FK
STRAIGHT = 0.995    # a planted leg never reaches more than this much of its full length: a hint of knee bend, never locked
REACH_R = 0.23      # a planted foot steps when the hip joint is this far off it sideways,
MAX_DROP = 0.04     # or the leg would need Root this much lower to reach it than where FK has the foot,
TURN_DEG = 28.0     # or FK has pivoted the foot this far on it (a turn)...
STEP_N = 4          # ...over this many frames (to where FK has it that many frames later)...
STEP_H = 0.035      # ...lifting this high mid-step
SMOOTH = 2          # plant weights ease in and out over 2 * SMOOTH + 1 frames, inside the planted run
POLE_F = 0.25       # the knee aims this far ahead of its FK position, toward the toes (knee over toes)
TIP0, TIP1 = 3.0, 8.0       # a foot FK pitches toes-down more than TIP1 deg stays on its toes (a popped heel, a relaxed
                            # knee with the heel up): it keeps that pitch, toes on the floor. Below TIP0 the sole goes
                            # flat; in between it blends. Flattening a pitched foot drops the heel, which needs Root
                            # lower (3-4 cm in the groove hold), so only roll (the lean) and toes-up get flattened
DROP_CAP = 0.05     # Root goes at most this much lower for one leg than the other leg needs
HEEL_MAX = 25.0     # a planted foot may rise this far onto its ball (heel up) before its leg pulls Root lower
Z = Vector((0, 0, 1))


def flat(v):
    return Vector((v.x, v.y, 0.0))


def smoothstep(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def frame_of(x, y):
    """the rotation whose columns are x (made perpendicular to y), y, x cross y"""
    y = y.normalized()
    x = (x - y * x.dot(y)).normalized()
    return Matrix((x, y, x.cross(y))).transposed()


def yaw_of(a, b):
    """signed angle about +Z from horizontal vector a to b"""
    return math.atan2(a.x * b.y - a.y * b.x, a.x * b.x + a.y * b.y)


class Legs:
    """one character's leg rig: sides, bone chains, rest lengths and frames, the soles' sample points"""
    def __init__(s, rig, rest_lowest, meshes=()):
        s.rig = rig
        B = rig.data.bones
        s.sides = [x for x in "LR" if all(n + x in B for n in ("thigh.", "shin.", "foot."))]
        s.chain, s.toe, s.parent, s.rest = {}, {}, {}, {}
        s.L1, s.L2, s.ank, s.knee, s.kf0, s.fwd0, s.sole = {}, {}, {}, {}, {}, {}, {}
        s.F, s.toe_head, s.ball = {}, {}, {}
        s.hips_z = B["hips"].head_local.z - rest_lowest if "hips" in B else 0.9
        s.low_bones = [b.name for b in B if b.name == "hips" or b.name == "head" or b.name.startswith("hand.")]
        mw_inv = rig.matrix_world.inverted()
        for x in s.sides:
            th, sh, ft = B["thigh." + x], B["shin." + x], B["foot." + x]
            toe = B.get("toe." + x)
            names = [th.name, sh.name, ft.name] + ([toe.name] if toe else [])
            s.chain[x], s.toe[x] = names, (toe.name if toe else None)
            s.parent[th.name] = th.parent.name
            for b in names + [th.parent.name]:
                s.rest[b] = B[b].matrix_local.to_3x3()
            s.L1[x] = (sh.head_local - th.head_local).length
            s.L2[x] = (ft.head_local - sh.head_local).length
            s.ank[x] = ft.head_local.z - rest_lowest
            s.knee[x] = sh.head_local.z - rest_lowest
            fy = flat(ft.matrix_local.col[1].to_3d())
            s.fwd0[x] = fy.normalized() if fy.length > 1e-4 else Vector((0, -1, 0))
            kf = -flat(th.matrix_local.col[2].to_3d())        # the way the knee bends at rest (bone Z is back)
            s.kf0[x] = kf.normalized() if kf.length > 1e-4 else Vector((0, -1, 0))
            # rest frames for the IK: x = the hinge the rest leg's own solve finds, so a rest leg solves to identity
            H, K, A = th.head_local, sh.head_local, ft.head_local
            u = (A - H).normalized()
            w = (K + s.kf0[x] * POLE_F) - H
            w = (w - u * w.dot(u)).normalized()
            n0 = w.cross(u).normalized()
            for b in (th, sh):
                s.F[b.name] = frame_of(n0, b.matrix_local.col[1].to_3d())
            # sole sample points (rest armature space), each with the bone that carries it: the lowest few cm of the
            # vertices whose strongest group is this foot (or its toe). The lowest of these sets the planted height.
            pts = []
            for m in meshes:
                gi = {g.name: g.index for g in m.vertex_groups}
                want = {gi[n]: n for n in (ft.name, s.toe[x]) if n and n in gi}
                if not want:
                    continue
                M = mw_inv @ m.matrix_world
                for v in m.data.vertices:
                    if not v.groups:
                        continue
                    g = max(v.groups, key=lambda g: g.weight)
                    if g.group in want:
                        pts.append((want[g.group], M @ v.co))
            if pts:
                lo = min(p.z for _, p in pts)
                pts = [(b, p) for b, p in pts if p.z < lo + 0.06]
                if len(pts) > 200:
                    pts = pts[::len(pts) // 200 + 1]
            else:                                 # no mesh: heel under the ankle and the foot's tip, on the floor
                pts = [(ft.name, Vector((A.x, A.y, rest_lowest))), (ft.name, Vector((ft.tail_local.x, ft.tail_local.y, rest_lowest)))]
            s.sole[x] = [(b, p - B[b].head_local) for b, p in pts]
            # the ball of the foot: on the floor under the foot bone's tip (with toe bones that is the toe joint), from
            # the ankle. Planted feet are anchored by it, so a heel that pops pivots on it instead of sliding the toes
            s.ball[x] = Vector((ft.tail_local.x, ft.tail_local.y, ft.head_local.z - s.ank[x])) - ft.head_local
            if toe:
                s.toe_head[x] = toe.head_local - ft.head_local

    def sole_low(s, x, Rf, Rt=None):
        """the lowest sole point's height above the ankle for a foot at armature rotation Rf (toe at Rt)"""
        ft, toe = s.chain[x][2], s.toe[x]
        Rf_rel = Rf @ s.rest[ft].transposed()
        Rt_rel = (Rt if Rt is not None else Rf) @ s.rest[toe].transposed() if toe else None
        lo = 1e9
        for b, o in s.sole[x]:
            if b == ft:
                z = (Rf_rel @ o).z
            else:
                z = (Rf_rel @ s.toe_head[x]).z + (Rt_rel @ o).z
            lo = min(lo, z)
        return lo


def read(legs):
    """the evaluated FK pose: per side thigh/shin/foot heads, foot (and toe) rotation, the thigh's parent rotation and
    every chain bone's basis; Root's height; whether the body is off its feet (kneeling, fallen)"""
    pb = legs.rig.pose.bones
    fr = {"root": pb["Root"].location.y}
    off = min(pb[b].head.z for b in legs.low_bones) < 0.3 or any(pb[b].tail.z < 0.3 for b in legs.low_bones if b.startswith("hand."))
    for x in legs.sides:
        th, sh, ft = legs.chain[x][:3]
        toe = legs.toe[x]
        d = {"H": pb[th].matrix.translation.copy(), "K": pb[sh].matrix.translation.copy(), "A": pb[ft].matrix.translation.copy(),
             "Rf": pb[ft].matrix.to_3x3(), "Rt": pb[toe].matrix.to_3x3() if toe else None,
             "Rp": pb[legs.parent[th]].matrix.to_3x3(),
             "qb": {b: pb[b].rotation_quaternion.copy() for b in legs.chain[x]}}
        d["low"] = d["A"].z + legs.sole_low(x, d["Rf"], d["Rt"])      # the foot's lowest point above the floor
        if d["K"].z < 0.75 * legs.knee[x]:
            off = True              # kneeling or falling: no standing pose takes a knee below 85% of its rest height
        fr[x] = d
    fr["off"] = off
    return fr


def ball_off(legs, x, Rf):
    """the ball of the foot from the ankle, for a foot at armature rotation Rf"""
    return (Rf @ legs.rest[legs.chain[x][2]].transposed()) @ legs.ball[x]


def foot_at(legs, x, yaw, pitch):
    """a planted foot turned yaw (rad) from rest and pitched toes-down pitch (deg): its rotation, its toe's (flat on the
    floor), the ankle height that puts its lowest sole point on the floor"""
    ft, toe = legs.chain[x][2], legs.toe[x]
    Rz = Matrix.Rotation(yaw, 3, "Z")
    R = Rz
    if pitch > 0:
        R = Matrix.Rotation(math.radians(pitch), 3, Z.cross(Rz @ legs.fwd0[x])) @ Rz
    Rf = R @ legs.rest[ft]
    Rt = Rz @ legs.rest[toe] if toe else None
    return Rf, Rt, -legs.sole_low(x, Rf, Rt)


def foot_goal(legs, x, d):
    """the planted foot for FK foot d: the rest foot turned by the FK foot's yaw, sole flat, or kept on its toes when FK
    pitches it toes-down. Returns (rotation, toe rotation, ankle height, yaw, kept pitch)"""
    ft = legs.chain[x][2]
    Rrel = d["Rf"] @ legs.rest[ft].transposed()
    f3 = Rrel @ legs.fwd0[x]
    f = flat(f3)
    if f.length < 0.3:                         # toes straight down: take the yaw from the foot's side axis
        f = flat(Rrel @ Z.cross(legs.fwd0[x])).cross(Z)
    f.normalize()
    yaw = yaw_of(legs.fwd0[x], f)
    pitch = math.degrees(-math.asin(max(-1.0, min(1.0, f3.normalized().z))))
    keep = pitch * smoothstep((pitch - TIP0) / (TIP1 - TIP0)) if pitch > TIP0 else 0.0
    Rf, Rt, z = foot_at(legs, x, yaw, keep)
    return Rf, Rt, z, yaw, keep


def planted_goal(legs, x, d, xy, zl=0.0):
    """goal for a foot planted with its ball at xy (FK pitch kept): (ankle target, rotation, toe rotation, (xy, yaw,
    pitch, zl))"""
    Rf, Rt, z, yaw, keep = foot_goal(legs, x, d)
    v = xy - ball_off(legs, x, Rf).xy
    return (Vector((v.x, v.y, z + zl)), Rf, Rt, (xy.copy(), yaw, keep, zl))


def need_drop(D, R):
    """how far the hip must come down so a target at offset D from it is within reach R"""
    r2 = D.x * D.x + D.y * D.y
    m = math.sqrt(max(R * R - r2, (0.3 * R) ** 2))
    return max(0.0, -m - D.z)


def qslerp(a, b, t):
    if a.dot(b) < 0:
        b = -b
    return a.slerp(b, t)


def solve(legs, fr, w, goal, dip=0.0):
    """one frame. w: side -> plant weight 0..1; goal: side -> (target ankle position, foot rotation, toe rotation).
    Returns ({bone: basis Quaternion}, root drop, worst miss of a planted target)"""
    goal = dict(goal)

    def need(x, g):
        return w[x] * need_drop(fr[x]["A"].lerp(g[0], w[x]) - fr[x]["H"], STRAIGHT * (legs.L1[x] + legs.L2[x]))
    nd = {x: need(x, goal[x]) for x in legs.sides if w[x] > 0}
    # Root comes down only as far as the leg that needs least asks; a planted leg that needs more first rises onto the
    # ball of its foot (heel up, up to HEEL_MAX: the relaxed leg of a contrapposto) and only then pulls Root lower.
    # A lean then costs a heel lift, not 3-4 cm of the whole body (which moved every hand contact solved on it)
    if len(nd) > 1:
        base = min(nd.values())
        for x in nd:
            aux = goal[x][3] if len(goal[x]) > 3 else None
            if aux is None or nd[x] <= base + 1e-4:
                continue
            xy, yaw, p0, zl = aux
            top = max(HEEL_MAX, min(p0 + HEEL_MAX, 65.0))   # a foot already on its toes may point them further
            if p0 >= top:
                continue

            def at(p):                         # pivoting on the ball: it stays on its anchor
                Rf, Rt, z = foot_at(legs, x, yaw, p)
                v = xy - ball_off(legs, x, Rf).xy
                return (Vector((v.x, v.y, z + zl)), Rf, Rt, aux)
            hi = at(top)
            if need(x, hi) > base + 1e-4:
                goal[x] = hi
            else:
                lo_p, hi_p = p0, top
                for _ in range(10):
                    mid = 0.5 * (lo_p + hi_p)
                    if need(x, at(mid)) > base + 1e-4: lo_p = mid
                    else: hi_p = mid
                goal[x] = at(hi_p)
            nd[x] = need(x, goal[x])
    drop = max(nd.values()) if nd else 0.0
    if nd and drop > min(nd.values()) + DROP_CAP:   # never fold the standing leg to reach a foot the pose leaves high:
        drop = min(nd.values()) + DROP_CAP          # that foot stops short (counted as unreachable)
    wmax = max([w[x] for x in legs.sides] + [0.0])
    drop += dip * wmax
    out, miss = {}, 0.0
    if wmax <= 0 and drop < 1e-6:
        return out, 0.0, 0.0
    down = Vector((0, 0, drop))
    for x in legs.sides:
        d, wx = fr[x], w[x]
        if wx <= 0 and drop < 1e-6:
            continue
        th, sh, ft = legs.chain[x][:3]
        toe = legs.toe[x]
        L1, L2 = legs.L1[x], legs.L2[x]
        H = d["H"] - down
        if wx > 0:
            T = d["A"].lerp(goal[x][0], wx)
            Rf = Quaternion(d["Rf"].to_quaternion())
            Rf = qslerp(Rf, goal[x][1].to_quaternion(), wx).to_matrix()
        else:                                  # a lifted foot stays where FK has it while the hips come down
            T, Rf = d["A"], d["Rf"]
        # knee pole: ahead of the FK knee, the way the (new) foot points
        Rrel = Rf @ legs.rest[ft].transposed()
        fwd = flat(Rrel @ legs.fwd0[x])
        if fwd.length < 0.3:
            fwd = flat(Rrel @ Z.cross(legs.fwd0[x])).cross(Z)
        yaw = yaw_of(legs.fwd0[x], fwd.normalized())
        pole = d["K"] - down + Matrix.Rotation(yaw, 3, "Z") @ legs.kf0[x] * POLE_F
        D = T - H
        dist = D.length
        dmax, dmin = STRAIGHT * (L1 + L2), abs(L1 - L2) + 0.1 * (L1 + L2)
        if wx > 0:
            miss = max(miss, dist - dmax)
        dist_c = min(dmax, max(dmin, dist))
        u = D / dist if dist > 1e-6 else Vector((0, 0, -1))
        a = (dist_c * dist_c + L1 * L1 - L2 * L2) / (2 * dist_c)
        h = math.sqrt(max(0.0, L1 * L1 - a * a))
        wv = pole - H
        wv = wv - u * wv.dot(u)
        if wv.length < 1e-6:
            wv = fwd - u * fwd.dot(u)
        wv.normalize()
        K = H + u * a + wv * h
        A = H + u * dist_c
        n = wv.cross(u).normalized()
        Rt_ = frame_of(n, K - H) @ legs.F[th].transposed() @ legs.rest[th]
        Rs_ = frame_of(n, A - K) @ legs.F[sh].transposed() @ legs.rest[sh]
        par = legs.parent[th]

        def basis(Pp, Pr, Br, Rd):
            return ((Pp @ legs.rest[Pr].transposed() @ Br).transposed() @ Rd).to_quaternion().normalized()
        out[th] = basis(d["Rp"], par, legs.rest[th], Rt_)
        out[sh] = basis(Rt_, th, legs.rest[sh], Rs_)
        out[ft] = basis(Rs_, sh, legs.rest[ft], Rf)
        if toe:
            q = d["qb"][toe]
            if wx > 0:                         # the toe relative to its (new) foot, flat on the floor when planted
                want = (Rf.transposed() @ goal[x][2]) if goal[x][2] is not None else None
                qt = (legs.rest[ft].transposed() @ legs.rest[toe]).transposed() @ want if want is not None else Matrix.Identity(3)
                q = qslerp(q, qt.to_quaternion(), wx)
            out[toe] = q
        for b in legs.chain[x]:                # same hemisphere as the FK basis: keys interpolate the short way
            if out[b].dot(d["qb"][b]) < 0:
                out[b] = -out[b]
    return out, drop, miss


def classify(legs, fr):
    """per side: planted (True) or lifted (False); None for the whole frame when the legs must stay FK"""
    if fr["off"]:
        return None
    lows = {x: fr[x]["low"] for x in legs.sides}
    if all(v > AIR_T for v in lows.values()):
        return None
    return {x: lows[x] <= LIFT_T for x in legs.sides}


def plant_pose(legs):
    """plant the pose currently on the rig (after a view-layer update), each foot where FK has it (no steps).
    Returns ({bone: basis Quaternion}, root drop)"""
    fr = read(legs)
    c = classify(legs, fr)
    if c is None:
        return {}, 0.0
    w = {x: 1.0 if c[x] else 0.0 for x in legs.sides}
    goal = {}
    for x in legs.sides:
        goal[x] = planted_goal(legs, x, fr[x], (fr[x]["A"] + ball_off(legs, x, fr[x]["Rf"])).xy)
    q, drop, _ = solve(legs, fr, w, goal)
    return q, drop


# ------------------------------------------------------------------------------------------------ actions
LOG = {}          # action name -> stats and per-frame plant weights (build_duet writes it next to its outputs)


def _bad(legs, x, anc, ayaw, A, H, Y, off):
    """> 1 when a planted foot with its ball on anc is out of comfortable reach of FK's hip joint H, or FK has turned it
    (yaw Y). A: FK ankle; off: FK ball minus ankle (xy)"""
    anc = anc - off
    D = anc.to_3d() - H
    D.z = 0
    r = D.length
    R = STRAIGHT * (legs.L1[x] + legs.L2[x])
    Df = A - H
    # (a leaning foot that floats in FK needs Root lower wherever it lands: only what the anchor adds counts)
    drop = need_drop(Vector((D.x, D.y, legs.ank[x] - H.z)), R) - need_drop(Vector((Df.x, Df.y, legs.ank[x] - H.z)), R)
    turn = abs(math.degrees(math.atan2(math.sin(Y - ayaw), math.cos(Y - ayaw))))
    rf = (A.xy - H.xy).length                  # where FK wants it: a wide stance is not a reason to step
    return max(r / max(REACH_R, rf + 0.08), drop / MAX_DROP, turn / TURN_DEG)


def _plan(legs, A, H, Y, w, raw, off, start=None, end=None, mean=None):
    """targets for both feet along a linear run of frames. A, H: per side, per frame FK ankle and hip-joint positions;
    Y: FK foot yaw; w: plant weights. A planted foot keeps its anchor while its leg can comfortably reach it from where
    FK puts the hip (the hips sway and turn over it: that is the point); it steps (to where FK has it STEP_N frames on)
    only when the hip is more than REACH_R off it sideways, the leg would need Root lower than MAX_DROP, or the foot has
    pivoted more than TURN_DEG on it. One foot at a time: the one further out of reach goes first, the other after it
    lands. end: per side, settle on this xy by the last frame (the action's last pose, or the loop seam).
    Returns ({side: [(xy, z lift, stepping) or None]}, {side: steps})"""
    sides = legs.sides
    n = len(w[sides[0]])
    out = {x: [None] * n for x in sides}
    steps = {x: 0 for x in sides}
    anc, ayaw, stepping, last = {}, {}, {}, {}
    for x in sides:
        last[x] = [0] * n                      # the last frame of the planted run each frame is in
        k = n - 1
        while k >= 0:
            if w[x][k] > 0:
                b = k
                while k >= 0 and w[x][k] > 0:
                    last[x][k] = b
                    k -= 1
            else:
                k -= 1
    for k in range(n):
        need = {}
        for x in sides:
            if w[x][k] <= 0:
                anc[x] = stepping[x] = None
                continue
            if anc.get(x) is None:             # a planted run begins
                if mean is not None:
                    anc[x] = mean[x].copy()
                elif k == 0 and start and start.get(x) is not None:
                    anc[x] = start[x].copy()
                else:
                    c = next((m for m in range(k, last[x][k] + 1) if raw[x][m]), k)
                    anc[x] = A[x][c].xy.copy()
                ayaw[x] = Y[x][k]
                stepping[x] = None
            if stepping.get(x) or mean is not None:
                continue
            # how far out of comfortable reach the anchor is now or within the next STEP_N frames (looking ahead,
            # the step starts in time, and the other foot can still take its turn after it)
            bad = max(_bad(legs, x, anc[x], ayaw[x], A[x][m] - off[x][m].to_3d(), H[x][m], Y[x][m], off[x][m])
                      for m in range(k, min(k + STEP_N, last[x][k]) + 1))
            if bad > 1 and w[x][k] >= 0.999 and last[x][k] - k >= 2:
                need[x] = bad
        for x in sorted(need, key=lambda x: -need[x]):
            if any(stepping.get(y) for y in sides if y != x):
                continue                       # the other foot is in the air: wait for it to land
            j = min(k + STEP_N, last[x][k])
            stepping[x] = (k, j, anc[x].copy(), A[x][j].xy.copy())
            steps[x] += 1
        for x in sides:
            if w[x][k] <= 0:
                continue
            st = stepping.get(x)
            if st:
                k0, j, a0, e = st
                t = (k - k0) / (j - k0)
                out[x][k] = (a0.lerp(e, smoothstep(t)), STEP_H * math.sin(math.pi * t), True)
                if k >= j:
                    anc[x], ayaw[x], stepping[x] = e.copy(), Y[x][k], None
            else:
                out[x][k] = (anc[x].copy(), 0.0, False)
    # settle onto the end spots, one foot after the other (the further one first), each over STEP_N frames
    todo = []
    for x in sides:
        if end and end.get(x) is not None and out[x][n - 1] is not None:
            off = end[x] - out[x][n - 1][0]
            if off.length > 0.002:
                todo.append((off.length, x, off))
    todo.sort(key=lambda t: -t[0])
    for i, (ln, x, off) in enumerate(todo):
        j1 = n - 1 - (len(todo) - 1 - i) * (STEP_N + 1)
        j0 = j1 - STEP_N
        a = n - 1
        while a > 0 and out[x][a - 1] is not None:
            a -= 1
        j0, j1 = max(a, j0), max(a, j1)
        hz = STEP_H if ln > 0.01 else 0.0      # under 1 cm it slides
        for m in range(j0, n):
            p, z, st = out[x][m]
            t = min(1.0, (m - j0) / max(1, j1 - j0))
            lift = hz * math.sin(math.pi * t) if m <= j1 else 0.0
            out[x][m] = (p + off * smoothstep(t), max(z, lift), st or (lift > 0))
        steps[x] += hz > 0
    return out, steps


def _fcurve(cb, path, i, cyclic):
    fc = next((c for c in cb.fcurves if c.data_path == path and c.array_index == i), None)
    if fc is None:
        fc = cb.fcurves.new(path, index=i)
        if cyclic:
            fc.modifiers.new("CYCLES")
    return fc


def plant_action(rig, act, legs, scn, meshes=(), opts=None, name=None):
    """plant every frame of act on rig and key the legs and Root's height on every frame. opts: exempt (skip),
    dip=(depth m, period frames, phase frame): Root lower by depth at each beat so the knees bend on it; hold: a loop's
    feet stay on frame 0's spots (not their mean); edge_dip: Root lower by this much at the first and last frames, easing
    out over 6 (a paired move cutting in and out of duo_groove's frame-0 dip); pin={side: xy}:
    the feet start and end on these spots (a paired move begins and ends in the duo_groove hold)."""
    opts = opts or {}
    name = name or act.name
    if opts.get("exempt"):
        print("PLANT %-14s exempt" % name)
        LOG[name] = {"exempt": True}
        return LOG[name]
    ad = rig.animation_data
    ad.action = act
    if act.slots and ad.action_slot != act.slots[0]:
        ad.action_slot = act.slots[0]
    mods = [m for me in meshes for m in me.modifiers if m.type == "ARMATURE" and m.show_viewport]
    for m in mods:
        m.show_viewport = False
    s, e = int(act.frame_range[0]), int(act.frame_range[1])
    N = e - s + 1
    cyc = bool(act.use_cyclic) and N > 2
    P = N - 1 if cyc else N                    # cyclic: frame e is frame s again
    frs = []
    for i in range(N):
        scn.frame_set(s + i)
        frs.append(read(legs))
    sides = legs.sides
    cls = [classify(legs, fr) for fr in frs]
    skip = [c is None for c in cls]
    raw = {x: [bool(c and c[x]) for c in cls] for x in sides}

    def idx(i):
        return i % P if cyc else min(P - 1, max(0, i))
    W = {}
    for x in sides:                            # erode the planted runs, then ease: the weight is 0 on every lifted frame
        er = [all(raw[x][idx(i + k)] for k in range(-SMOOTH, SMOOTH + 1)) for i in range(P)]
        W[x] = [0.0 if not raw[x][i] else smoothstep(sum(er[idx(i + k)] for k in range(-SMOOTH, SMOOTH + 1)) / (2 * SMOOTH + 1))
                for i in range(P)]
    # targets: loops whose feet never lift keep one spot per foot (the mean of its FK path) unless a leg can't reach
    # it; otherwise anchors and steps along the frames (a loop settles back onto its first spot at the seam)
    # plan on the ball of each foot (xy; z stays the ankle's): a heel pop pivots on it, the ankle moves 5-8 cm
    OFF = {x: [ball_off(legs, x, fr[x]["Rf"]).xy for fr in frs] for x in sides}
    A = {x: [(fr[x]["A"].xy + OFF[x][i]).to_3d() + Vector((0, 0, fr[x]["A"].z)) for i, fr in enumerate(frs)] for x in sides}
    H = {x: [fr[x]["H"] for fr in frs] for x in sides}
    Y = {x: [foot_goal(legs, x, fr[x])[3] for fr in frs] for x in sides}
    Wn = {x: W[x] + ([W[x][0]] if cyc else []) for x in sides}
    rawn = {x: raw[x][:N] for x in sides}
    pin = opts.get("pin") or {}
    mean_used = {}
    tgt = None
    if cyc and all(v > 0 for x in sides for v in W[x]):
        mean = {x: sum((A[x][i].xy for i in range(P)), Vector((0, 0))) / P for x in sides}
        if opts.get("hold"):                   # the spot of frame 0 instead: it is the pose every paired move cuts in on
            mean = {x: A[x][0].xy.copy() for x in sides}
        ok = all(_bad(legs, x, mean[x], Y[x][i], A[x][i] - OFF[x][i].to_3d(), H[x][i], Y[x][i], OFF[x][i]) <= 1
                 for x in sides for i in range(P))
        if ok:
            tgt, steps = _plan(legs, A, H, Y, Wn, rawn, OFF, mean=mean)
            mean_used = {x: True for x in sides}
    if tgt is None:
        if cyc:
            tgt, steps = _plan(legs, A, H, Y, Wn, rawn, OFF)
            tgt, steps = _plan(legs, A, H, Y, Wn, rawn, OFF, start={x: (tgt[x][0][0] if tgt[x][0] else None) for x in sides},
                               end={x: (tgt[x][0][0] if tgt[x][0] and tgt[x][-1] else None) for x in sides})
        else:
            tgt, steps = _plan(legs, A, H, Y, Wn, rawn, OFF, start=pin or None,
                               end={x: pin.get(x, A[x][-1].xy) for x in sides})
    W = {x: W[x] + ([W[x][0]] if cyc else []) for x in sides}
    dip, edge = opts.get("dip"), opts.get("edge_dip", 0.0)
    res, drops, misses = [], [], []
    for i, fr in enumerate(frs):
        w = {x: (W[x][i] if tgt[x][i] is not None else 0.0) for x in sides}
        goal = {}
        for x in sides:
            if tgt[x][i] is None:
                goal[x] = (fr[x]["A"], fr[x]["Rf"], fr[x]["Rt"])
            else:
                xy, zl, _ = tgt[x][i]
                goal[x] = planted_goal(legs, x, fr[x], xy, zl)
        dd = dip[0] * (0.5 + 0.5 * math.cos(2 * math.pi * (s + i - dip[2]) / dip[1])) if dip else 0.0
        if edge:                               # the loop it cuts in from dips here too: ease out of and back into it
            dd += edge * (1 - smoothstep(min(i, N - 1 - i) / 6.0))
        q, drop, miss = solve(legs, fr, w, goal, dd)
        res.append(q)
        drops.append(drop)
        misses.append(miss)
    # keys: every chain bone on every frame (the FK basis where the solve left a leg alone), quaternion signs continuous
    cb = act.layers[0].strips[0].channelbag(act.slots[0])
    flips = 0
    for x in sides:
        for b in legs.chain[x]:
            path = 'pose.bones["%s"].rotation_quaternion' % b
            fcs = [_fcurve(cb, path, k, cyc) for k in range(4)]
            prev = None
            for i, fr in enumerate(frs):
                q = res[i].get(b, fr[x]["qb"][b])
                if prev is not None and q.dot(prev) < 0:
                    q = -q
                    flips += 1
                prev = q
                for k in range(4):
                    fcs[k].keyframe_points.insert(s + i, q[k], options={"FAST"})
            for fc in fcs:
                fc.update()
    fc = _fcurve(cb, 'pose.bones["Root"].location', 1, cyc)
    for i, fr in enumerate(frs):
        fc.keyframe_points.insert(s + i, fr["root"] - drops[i], options={"FAST"})
    fc.update()
    for m in mods:
        m.show_viewport = True
    st = {"frames": N, "max_drop": round(max(drops), 4), "skipped": sum(skip),
          "planted": {x: sum(1 for v in W[x] if v >= 0.999) for x in sides}, "steps": steps,
          "mean_anchor": mean_used, "unreachable": [s + i for i, m in enumerate(misses) if m > 0.005],
          "worst_miss": round(max(misses), 4), "sign_fixes": flips,
          "w": {x: [round(v, 3) for v in W[x]] for x in sides}, "drop": [round(v, 4) for v in drops],
          "step": {x: [bool(t and t[2]) for t in tgt[x]] for x in sides},
          "t0": {x: (list(tgt[x][0][0]) if tgt[x][0] is not None else None) for x in sides}}
    LOG[name] = st
    print("PLANT %-14s frames %3d  max drop %.3f  planted L %d R %d  steps L %d R %d  FK frames %d%s%s" % (
        name, N, st["max_drop"], st["planted"].get("L", 0), st["planted"].get("R", 0), steps.get("L", 0), steps.get("R", 0),
        st["skipped"], ("  mean anchor %s" % "".join(k for k, v in mean_used.items() if v)) if mean_used else "",
        ("  UNREACHABLE frames %s (worst %.3f m)" % (st["unreachable"], st["worst_miss"])) if st["unreachable"] else ""))
    return st

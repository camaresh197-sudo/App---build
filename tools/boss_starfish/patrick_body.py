# Patrick body module (rebuild v42). Final units, front is -Y; .L is his left (+X).
# Proportions are the old builder's after its squat remap (hip 0.80, shoulder 1.152,
# neck top 1.26, knee 0.444, ankle 0.142, head from patrick_head.py sits at 1.586+),
# so every landmark in boss.gd and build_duet.py still lands.
# Parts: pelvis + bulge, studded belt, belly, short tee, open spiked vest, choker with
# an O-ring, ripped skinny jeans, platform boots, starfish arms with tube feet, tail.
import bpy, math
from mathutils import Vector, Matrix, Quaternion

HIP_F, SH_Z, NECK_TOP = 0.80, 1.152, 1.26
KNEE_Z, ANK_Z = 0.444, 0.142
SIDES = 24

MATS = {}
def mat(name, hexcol, rough=0.6, metal=0.0):
    if name in MATS: return MATS[name]
    if name in bpy.data.materials: MATS[name] = bpy.data.materials[name]; return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = tuple((int(hexcol[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (1.0,)
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    MATS[name] = m; return m
SKIN = mat("skin_magenta", "9c1f86", 0.5); SPOT = mat("spot_yellow", "ffe36b", 0.5)
JEANS = mat("jeans_pink", "e0568f", 0.75); BLACK = mat("boot_black", "191419", 0.45)
TEE = mat("tee_white", "ecebe4", 0.7); VEST = mat("vest_pink", "ff2f8d", 0.5)
METAL = mat("studs", "d8dce4", 0.2, 1.0); LACE = mat("lace_pink", "ff3e9a", 0.6)

def _ring(c, u, v, r, n, sy=1.0, a0=0.0, span=2 * math.pi):
    return [c + u * (r * math.cos(a0 + span * i / n)) + v * (r * sy * math.sin(a0 + span * i / n)) for i in range(n)]

def prism(part, z0, z1, r0, r1, m, sides=SIDES, sy=1.0, rings=6, caps=True, a0=0.0, span=2 * math.pi, cx=0.0, cy=0.0):
    """a vertical ring stack round the axis at (cx, cy)"""
    rows = []
    for k in range(rings + 1):
        t = k / rings
        rows.append(_ring(Vector((cx, cy, z0 + (z1 - z0) * t)), Vector((1, 0, 0)), Vector((0, 1, 0)),
                          r0 + (r1 - r0) * t, sides, sy, a0, span))
    R = part.grid(rows, m, closed=(span >= 2 * math.pi - 1e-6))
    if caps and span >= 2 * math.pi - 1e-6:
        part.fan(R[0], Vector((cx, cy, z0)), m, flip=True)
        part.fan(R[-1], Vector((cx, cy, z1)), m)
    return R

def tube(part, a, b, r0, r1, m, sides=SIDES, rings=10, bulge=0.0, up=Vector((0, -1, 0)), caps=True):
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    u = d.cross(up).normalized(); v = d.cross(u).normalized()
    rows = []
    for k in range(rings + 1):
        t = k / rings
        r = (r0 + (r1 - r0) * t) * (1.0 + bulge * math.sin(math.pi * t))
        rows.append(_ring(a.lerp(b, t), u, v, r, sides))
    R = part.grid(rows, m)
    if caps:
        part.fan(R[0], a, m, flip=True)
        part.fan(R[-1], b, m)
    return R

def ball(part, c, size, m, nu=20, nv=12):
    if isinstance(size, (int, float)): size = (size, size, size)
    rx, ry, rz = size
    c = Vector(c); rows = []
    for k in range(1, nv):
        th = math.pi * k / nv
        z = rz * math.cos(th); rr = math.sin(th)
        rows.append([c + Vector((rx * rr * math.cos(2 * math.pi * i / nu),
                                 ry * rr * math.sin(2 * math.pi * i / nu), z)) for i in range(nu)])
    R = part.grid(rows, m)
    part.fan(R[0], c + Vector((0, 0, rz)), m)
    part.fan(R[-1], c - Vector((0, 0, rz)), m, flip=True)
    return R

def squircle(part, c, size, m, n=3.0, nu=16, nv=10):
    P = P_superbox(size[0], size[1], size[2], n=n, nu=nu, nv=nv)
    part.proto(P, Matrix.Translation(Vector(c)), m)

def build_body():
    # ---- pelvis, jeans, belt
    p = Part("pelvis", [JEANS])
    prism(p, 0.700, 0.880, 0.168, 0.180, JEANS, sides=24, sy=0.72, rings=8)
    ball(p, (0, -0.095, 0.706), (0.062, 0.050, 0.085), JEANS)            # the short bulge
    p.done()
    p = Part("belt", [BLACK, METAL])
    prism(p, 0.856, 0.888, 0.184, 0.184, BLACK, sides=24, sy=0.73, rings=3)
    for k in range(7):
        x = -0.09 + 0.03 * k
        # sit on the belt's elliptical front, not 4 cm in front of it (they used to float at y=-0.185)
        by = -0.73 * math.sqrt(max(0.0, 0.184 * 0.184 - x * x))
        squircle(p, (x, by - 0.004, 0.872), (0.011, 0.007, 0.011), METAL, n=2.0, nu=12, nv=8)
    p.done()
    # the belly: peeks below the tee hem, tucked behind the tee front above it (was 15 mm proud at the waist)
    p = Part("belly", [SKIN])
    ball(p, (0, -0.022, 0.925), (0.200, 0.112, 0.076), SKIN, nu=28, nv=16)
    p.done()
    # ---- short tee: an 8-gon with a FLAT front facet for the paper print (a0=22.5 deg puts a vertex-free facet at -Y,
    # so the front is the apothem _tee_front_y() in patrick_print.py expects instead of a centre ridge cutting the print)
    p = Part("tee", [TEE])
    prism(p, 0.960, 1.170, 0.222, 0.238, TEE, sides=8, sy=0.62, rings=10, a0=math.radians(22.5))
    prism(p, 1.170, 1.188, 0.238, 0.150, TEE, sides=12, sy=0.62, rings=3, a0=math.radians(15.0))
    p.done()
    # ---- open vest: a strip from front-left round the back to front-right, studs on both edges.
    # -Y is 270 deg, so the gap is centred there: strip starts at 327.5 and runs 245 deg.
    p = Part("vest", [VEST, METAL])
    a0 = math.radians(295.0); span = math.radians(310.0)
    prism(p, 0.942, 1.176, 0.238, 0.252, VEST, sides=22, sy=0.64, rings=10, caps=False, a0=a0, span=span)
    prism(p, 1.176, 1.200, 0.252, 0.176, VEST, sides=22, sy=0.68, rings=5, caps=False, a0=a0, span=span)
    for a in (a0 + math.radians(2), a0 + span - math.radians(2)):
        for k in range(5):
            z = 0.985 + 0.036 * k
            r = 0.238 + (0.252 - 0.238) * (z - 0.942) / (1.176 - 0.942) + 0.005
            squircle(p, (math.cos(a) * r, math.sin(a) * r * 0.64, z), (0.010, 0.010, 0.010), METAL, n=2.0, nu=10, nv=8)
    for s, sx in (("L", 1), ("R", -1)):
        for k in range(3):
            loc = Vector((sx * (0.135 + 0.032 * k), -0.008 + 0.008 * k, 1.186 - 0.010 * k))
            d = Vector((sx * 0.35, -0.05, 1)).normalized()
            M = Matrix.Translation(loc) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
            p.proto(P_cone(0.010, 0.048, 7, 4, 0.3), M, METAL)
    p.done()
    # ---- neck, choker with O-ring
    p = Part("neck", [SKIN])
    prism(p, 1.184, 1.264, 0.060, 0.055, SKIN, sides=20, rings=4)
    p.done()
    p = Part("choker", [BLACK, METAL])
    prism(p, 1.212, 1.238, 0.063, 0.063, BLACK, sides=20, rings=2)
    for k in range(9):
        a = -math.pi / 2 + (k - 4) * 0.30
        if abs(k - 4) < 0.6: continue
        squircle(p, (math.cos(a) * 0.068, math.sin(a) * 0.068, 1.225), (0.007, 0.007, 0.007), METAL, n=2.0, nu=10, nv=8)
    p.proto(P_torus(0.013, 0.0030, 16, 8), Matrix.Translation((0, -0.070, 1.207)) @ Matrix.Rotation(math.radians(90), 4, "X"), METAL)
    p.done()
    # ---- legs: ripped skinny jeans, knock-kneed
    for s, sx in (("L", 1), ("R", -1)):
        hip = Vector((0.100 * sx, 0.0, HIP_F)); knee = Vector((0.110 * sx, -0.020, KNEE_Z)); ank = Vector((0.120 * sx, 0.0, ANK_Z))
        p = Part("thigh_" + s, [JEANS])
        tube(p, hip, knee, 0.096, 0.069, JEANS, sides=SIDES, rings=16, bulge=0.03)
        p.done()
        # rigid ball joints (like the suit sleeves / elbows): a ball at the pivot cannot collapse when the child bends,
        # and stops the fat thigh/shin cap planes from swinging out through the pelvis or crossing at a deep knee bend
        p = Part("hipjoint_" + s, [JEANS])
        ball(p, hip, (0.094, 0.094, 0.094), JEANS, nu=24, nv=14)
        p.done()
        p = Part("kneejoint_" + s, [JEANS])
        ball(p, knee, (0.069, 0.069, 0.069), JEANS, nu=24, nv=14)
        p.done()
        p = Part("shin_" + s, [JEANS])
        tube(p, knee, ank, 0.067, 0.049, JEANS, sides=SIDES, rings=16, bulge=0.02)
        p.done()
        p = Part("knee_rip_" + s, [SKIN])
        ball(p, (knee.x, knee.y - 0.086, knee.z), (0.034, 0.004, 0.030), SKIN, nu=16, nv=10)
        p.done()
        # ---- platform boots: shaft, sole, toe box, four pink straps, buckles
        ax = 0.120 * sx
        p = Part("boot_" + s, [BLACK, LACE, METAL])
        # one foot block from heel to toe, a slab under it, and the shaft rising out of it
        for cx, cy, cz, sz in ((ax - 0.006 * sx, -0.050, 0.019, (0.124, 0.310, 0.038)),
                               (ax - 0.006 * sx, -0.045, 0.074, (0.106, 0.282, 0.092))):
            M = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(-0.15 * sx, 4, "Z")
            p.proto(P_superbox(sz[0] / 2, sz[1] / 2, sz[2] / 2, n=4.0, nu=16, nv=10), M, BLACK)
        # v49 (user: "Those are his shins? Did you give him 3 legs?"): the shaft and its straps were built round x 0, so
        # both boots' shafts stood together between his shins; now each rises round its own ankle
        prism(p, 0.108, 0.300, 0.073, 0.073, BLACK, sides=SIDES, rings=6, cx=ax)   # straight: at 0.066 the shin poked out of its top
        for k, z in enumerate((0.130, 0.180, 0.230, 0.278)):
            r = 0.073 + 0.005
            prism(p, z, z + 0.018, r, r, LACE, sides=SIDES, rings=1, cx=ax)
            squircle(p, (ax + sx * (r + 0.004), 0, z + 0.009), (0.007, 0.021, 0.023), METAL, n=2.0, nu=10, nv=8)
        p.done()
    # ---- starfish arms, A-pose: tapered, spotted, tube feet on the inside, studded wrist band
    for s, sx in (("L", 1), ("R", -1)):
        sh = Vector((0.220 * sx, 0.0, SH_Z)); el = Vector((0.360 * sx, 0.0, 0.950))
        wr = Vector((0.480 * sx, -0.030, 0.756)); tip = Vector((0.520 * sx, -0.040, 0.684))
        d = (tip - wr).normalized()
        p = Part("sleeve_" + s, [TEE])
        tube(p, Vector((0.190 * sx, 0.0, 1.176)), Vector((0.300 * sx, 0.0, 1.048)), 0.086, 0.070, TEE, rings=8)
        p.done()
        p = Part("shoulderjoint_" + s, [TEE])
        ball(p, sh, (0.063, 0.063, 0.063), TEE, nu=22, nv=12)             # rigid to the upper arm: covers the tee/sleeve seam
        p.done()
        p = Part("upperarm_" + s, [SKIN, SPOT])
        tube(p, sh, el, 0.063, 0.051, SKIN, rings=16, bulge=0.02)
        p.done()
        p = Part("forearm_" + s, [SKIN, SPOT])
        tube(p, el, wr, 0.051, 0.030, SKIN, rings=16, bulge=0.015)
        tube(p, wr, wr + d * 0.030, 0.030, 0.012, SKIN, rings=3)          # stub hidden inside the palm (d was unset on L)
        p.done()
        p = Part("elbowjoint_" + s, [SKIN])
        ball(p, el, (0.052, 0.052, 0.052), SKIN, nu=22, nv=12)           # rigid to upperarm
        p.done()
        p = Part("wristjoint_" + s, [SKIN])
        ball(p, wr, (0.031, 0.031, 0.031), SKIN, nu=18, nv=10)            # rigid to forearm
        p.done()
        p = Part("wristband_" + s, [VEST, METAL])
        q = (wr - el).normalized()
        tube(p, wr - q * 0.082, wr - q * 0.034, 0.042, 0.039, VEST, rings=3)
        for k in range(10):
            a = 2 * math.pi * k / 10
            u = q.cross(Vector((0, -1, 0))).normalized(); v = q.cross(u).normalized()
            squircle(p, wr - q * 0.058 + u * 0.043 * math.cos(a) + v * 0.043 * math.sin(a), (0.006, 0.006, 0.006), METAL, n=2.0, nu=8, nv=6)
        p.done()
        # yellow spots down the front of the arm
        p = Part("armspots_" + s, [SPOT])
        for a_, b_, t_, r_ in ((sh, el, 0.45, 0.056), (sh, el, 0.72, 0.052), (el, wr, 0.25, 0.046), (el, wr, 0.55, 0.040), (el, wr, 0.82, 0.034)):
            c = a_.lerp(b_, t_)
            ball(p, (c.x, c.y - r_ * 0.90, c.z), (r_ * 0.30, r_ * 0.10, r_ * 0.30), SPOT, nu=12, nv=8)
        p.done()
        # chunky hand (W270 concept sheet): palm, four two-segment fingers, thumb
        n = Vector((-sx, 0, 0)); n = (n - d * n.dot(d)).normalized()
        a = d.cross(n).normalized()
        if a.y > 0: a = -a
        p = Part("hand_" + s, [SKIN, SPOT])
        M = Matrix((a, n, d)).transposed().to_4x4()
        p.proto(P_superbox(0.046, 0.023, 0.058, n=3.0, nu=16, nv=10), Matrix.Translation(wr + d * 0.050) @ M, SKIN)
        ball(p, wr + d * 0.055 - n * 0.024, (0.014, 0.014, 0.005), SPOT, nu=12, nv=8)
        HAND_JOINTS = globals().setdefault("HAND_JOINTS", {})
        for k, off in enumerate((0.028, 0.010, -0.010, -0.028)):
            b0 = wr + d * 0.092 + a * off
            c1 = math.radians(14 + 3 * k); c2 = math.radians(40 + 4 * k)
            d1 = (d * math.cos(c1) + n * math.sin(c1)).normalized()
            d2 = (d * math.cos(c2) + n * math.sin(c2)).normalized()
            p1 = b0 + d1 * 0.052
            p2 = p1 + d2 * 0.045
            tube(p, b0 - d1 * 0.008, p1, 0.0135, 0.0120, SKIN, sides=10, rings=2)
            tube(p, p1, p2, 0.0120, 0.0095, SKIN, sides=10, rings=2)
            HAND_JOINTS[(s, k)] = [b0, p1, p2]
        tb = wr + d * 0.032 + a * 0.030 + n * 0.010
        t1 = (d * 0.70 + a * 0.42 + n * 0.40).normalized()
        t2 = (d * 0.85 + a * 0.05 + n * 0.50).normalized()
        q1 = tb + t1 * 0.040; q2 = q1 + t2 * 0.033
        tube(p, tb, q1, 0.016, 0.0135, SKIN, sides=12, rings=2)
        tube(p, q1, q2, 0.0135, 0.0110, SKIN, sides=12, rings=2)
        HAND_JOINTS[(s, "thumb")] = [tb, q1, q2]
        p.done()
        p = Part("suckers_" + s, [SPOT])
        for a_, b_, ts in ((sh, el, (0.35, 0.6, 0.85, 0.97)), (el, wr, (0.15, 0.4, 0.65, 0.9))):
            d = (b_ - a_).normalized()
            n_in = d.cross(Vector((0, 1, 0))).normalized()
            if n_in.x * sx > 0: n_in = -n_in
            for t in ts:
                c = a_.lerp(b_, t)
                r = (0.063 + (0.051 - 0.063) * t) if a_ is sh else (0.051 + (0.030 - 0.051) * t)
                for yo in (-0.35, 0.35):
                    nn = (n_in + Vector((0, yo, 0))).normalized()
                    loc = c + nn * (r * 0.88)
                    M = Matrix.Translation(loc) @ nn.to_track_quat("Z", "Y").to_matrix().to_4x4()
                    p.proto(P_cone(0.009, 0.014, 8, 3, 0.5), M, SPOT)
        p.done()
    # ---- tail: a fifth starfish arm from the lower back, curving up and out
    p = Part("tail", [SKIN, SPOT])
    pts = [Vector(v) for v in ((0, 0.150, 0.820), (0.045, 0.225, 0.850), (0.085, 0.280, 0.930),
                               (0.100, 0.300, 1.030), (0.095, 0.285, 1.110))]
    P = [Vector(p_) for p_ in catmull(pts, 4)]
    F = ptframes(P, Vector((0, 0, 1)))
    n = len(P) - 1
    rows = tube_rows(P, F, 24, lambda i, a: 0.060 * (1 - 0.90 * (i / n)) + 0.005)
    R = p.grid(rows, SKIN)
    p.fan(R[-1], Vector(pts[-1]), SKIN)
    for c_, sz in (((0.056, 0.294, 0.865), (0.019, 0.008, 0.019)), ((0.094, 0.325, 0.974), (0.016, 0.007, 0.016)),
                   ((0.098, 0.311, 1.080), (0.011, 0.005, 0.011))):
        ball(p, c_, sz, SPOT, nu=12, nv=8)
    p.done()
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]

build_body()

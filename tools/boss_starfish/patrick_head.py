# patrick_head.py (v46): Patrick's star head, rebuilt for the hybrid face rig, exec'd into build_patrick.py's globals.
# User: "Massively increase their quality ... Quality, and not smoothing, is the most important", "Hybrid Rig 65-80 bones
# + 52 ARKit Blend Shapes", "it should be a hybrid bone rig like Jeff so you can really see him singing", 300k faces spread
# over all of him. Built in the old head space (before HEAD_T and the drop), so every landmark keeps its old place:
# same star outline (tips 0.29, valleys 0.13 round HC, tip 0 up), same front / back bulges, eyes, mouth and mohawk spots.
# The skin is ONE quad grid whose loops are concentric round the MOUTH (research face_rig.md / quality.md: loops round
# the lips for the lip shapes), running out to the star's rim, round a rounded rim and in over the back to a pole:
#   rays: 288, from the lip parting (a slit, closed at rest) out to the rim; rings: 14 lip / crease rings, 58 out to the
#   rim, 7 round the rim, 30 over the back. The lips are thick rubbery rolls (the lower one fuller), the parting rolls
#   inward into a mouth bag (lips colour, then dark), whose lower half the jaw bone opens.
# Eyes: a layered stack per eye (sclera / iris / pupil rings, a corneal bulge) in a fleshy socket mound, an upper lid
# shell that the lidU bone swings 88 deg about the eye centre to blink (plum eyeshadow, black liner on a thick rolled
# margin), a lower lid shell (lidL). Brow ridges above the eyes. Big buck teeth with a gap (head bone), small upper and
# lower teeth on gum arches, a fat grooved tongue on a 3-bone chain, a lip ring and an eyebrow barbell pair.
# Starfish skin: ~250 conical tubercles (Protoreaster "chocolate chip" sea star) and ~50 irregular yellow spots over the
# arms front and back, a 3-row lime mohawk of liberty spikes up the top point, clear tape on the mohawk and his cheek.
# Exports: HEAD ("head" object, vertex groups tag_head / fw_*), face_y(x, z), EYES {side: [centre, r]}, MOUTH_C, MOUTH_W,
# HQ (landmarks for the face rig, head space; build_patrick maps them with HEAD_T + head_pt).

HC = Vector((0.0, 0.0, 1.80))          # head centre
R_TIP, R_VAL = 0.29, 0.13              # star tip and valley radius (in the x-z plane, facing -Y)
B_F, B_B = 0.118, 0.135                # front / back bulge at the centre (v46: a solid head, not a thin wedge, in 3/4)
def star_dir(i):                        # direction of rim vertex i (even = tip, odd = valley); tip 0 points up
    a = math.pi / 2 + i * math.pi / 5
    return Vector((math.cos(a), 0.0, math.sin(a)))
def th_of(phi):                         # rim half-thickness (front) by angle round HC: thin tips, thick valleys
    return 0.03 + 0.034 * (1 - math.cos(5 * (phi - math.pi / 2))) / 2
def rr_of(phi):                         # in-plane radius of the rounded rim
    return 0.012 + 0.2 * th_of(phi)

# ---------------------------------------------------------------- the outline: the old star, its tips and valleys rounded
def _outline(rt, rv, sigma=0.011, n=3000):
    poly = [star_dir(i) * (rt if i % 2 == 0 else rv) for i in range(10)]
    P = np.array([[p.x, p.z] for p in poly])
    seg = np.linalg.norm(np.roll(P, -1, 0) - P, axis=1)
    L = seg.sum(); ds = L / n
    pts = []
    for i in range(10):
        a, b = P[i], P[(i + 1) % 10]
        m = max(1, int(round(seg[i] / ds)))
        for k in range(m): pts.append(a + (b - a) * k / m)
    pts = np.array(pts)
    m = len(pts); h = int(3 * sigma / ds)
    w = np.exp(-0.5 * ((np.arange(-h, h + 1) * ds) / sigma) ** 2); w /= w.sum()
    out = np.zeros_like(pts)
    for k, wk in zip(range(-h, h + 1), w): out += wk * np.roll(pts, -k, 0)
    return out
_rt = R_TIP
for _ in range(3):                                     # the smoothing pulls the tips in: push them back out to R_TIP
    OUT = _outline(_rt, R_VAL)
    _rt += R_TIP - np.linalg.norm(OUT, axis=1).max()
_tan = np.roll(OUT, -1, 0) - np.roll(OUT, 1, 0); _tan /= np.linalg.norm(_tan, axis=1)[:, None]
NRM = np.stack([_tan[:, 1], -_tan[:, 0]], 1)            # outward (the outline runs counter-clockwise in x-z)
if (NRM * OUT).sum(1).mean() < 0: NRM = -NRM
PHI = np.arctan2(OUT[:, 1], OUT[:, 0])
RR = np.array([rr_of(p) for p in PHI])
INL = OUT - NRM * RR[:, None]                           # the front / back surfaces end here; the rim bulges out to OUT
print("HEAD outline: tip radius %.4f valley %.4f" % (np.linalg.norm(OUT, axis=1).max(), np.linalg.norm(OUT, axis=1).min()))

def _ray_hit(poly, o, d):
    """first hit of the ray o + s d (s > 0) on the closed polyline poly (N x 2); returns (s, segment index, fraction)"""
    a = poly; b = np.roll(poly, -1, 0); e = b - a
    den = d[0] * e[:, 1] - d[1] * e[:, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        s = ((a[:, 0] - o[0]) * e[:, 1] - (a[:, 1] - o[1]) * e[:, 0]) / den
        u = ((a[:, 0] - o[0]) * d[1] - (a[:, 1] - o[1]) * d[0]) / den
    ok = (s > 1e-9) & (u >= -1e-9) & (u <= 1 + 1e-9) & np.isfinite(s)
    i = np.where(ok)[0]
    j = i[np.argmin(s[i])]
    return s[j], j, u[j]
# R_in(phi): the inner outline's radius round HC, tabulated
_PH = np.linspace(-math.pi, math.pi, 3601)
_RIN = np.array([_ray_hit(INL, np.zeros(2), np.array([math.cos(p), math.sin(p)]))[0] for p in _PH])
def r_in(phi): return float(np.interp(phi, _PH, _RIN))

def dome_y(x, z):
    """the front surface's depth (y, toward the viewer is -) of the smooth star head, before the face's features"""
    dx, dz = x - HC.x, z - HC.z
    phi = math.atan2(dz, dx); t = math.hypot(dx, dz) / r_in(phi)
    th = th_of(phi)
    return HC.y - (th + (B_F - th) * max(0.0, 1 - t ** 2.4))       # fuller than a parabola: volume out along the arms
def back_y(x, z):
    dx, dz = x - HC.x, z - HC.z
    phi = math.atan2(dz, dx); t = math.hypot(dx, dz) / r_in(phi)
    th = th_of(phi) * 0.9
    return HC.y + th + (B_B - th) * max(0.0, 1 - t ** 2.2)

# ---------------------------------------------------------------- landmarks (old places)
M_X, M_Z = 0.015, 1.735                 # the middle of the mouth (old MOUTH_C x, z)
MOUTH_W = 0.062                         # half-width ("M" of the shape recipes)
M_TILT = math.radians(-4)               # lopsided: his left corner a touch higher (old rot=(0, -4 deg, 0))
SLIT_B = 0.0016                         # the parting's half-height at rest (closed)
EYE_DEF = {"L": (0.064, 1.845, 0.058), "R": (-0.062, 1.848, 0.05)}     # x, z, radius (his left eye a bit bigger)
EYES = {}
for s_, (x, z, r) in EYE_DEF.items():
    EYES[s_] = [Vector((x, dome_y(x, z) + r * 0.35, z)), r]
TEETH_X = 0.0092                        # buck teeth either side of the mouth's middle, a 2 mm gap between them

def mrot(dx, dz):
    c, s = math.cos(M_TILT), math.sin(M_TILT)
    return dx * c + dz * s, -dx * s + dz * c

# ---------------------------------------------------------------- the face's features as depth offsets (- = forward)
def _bump2(x, z, cx, cz, r):
    return _fall(math.hypot(x - cx, z - cz), r)
def features(x, z, y):
    """the dome's y at (x, z) -> y with eye sockets, brow ridges, cheeks, chin, and a fine organic undulation"""
    for s_, (c, r) in EYES.items():
        rho = math.hypot(x - c.x, z - c.z)
        if rho < 1.75 * r:
            y -= 0.12 * r * _sm((1.7 * r - rho) / (0.7 * r))                     # the socket mound hugging the ball
            # brow ridge: an arch above the eye, strongest over its outer half
            sg = 1 if c.x > 0 else -1
            ang = math.atan2(z - c.z, (x - c.x) * sg)                          # 0 = outward, pi/2 = up
            if 0.15 < ang < 2.9:
                k = _fall(abs(rho - 1.42 * r), 0.42 * r) * _sm((ang - 0.15) / 0.5) * _sm((2.9 - ang) / 0.6)
                y -= 0.11 * r * k * (0.75 + 0.25 * math.cos(ang))
            if rho < 0.97 * r:                                                  # inside the eye: behind the ball
                ys = c.y - math.sqrt(max(0.0, (0.975 * r) ** 2 - rho ** 2))
                y = max(y, ys + 0.002 * r / 0.058)
        else:
            sg = 1 if c.x > 0 else -1
    for sg in (1, -1):                                                          # cheeks beside the mouth corners
        y -= 0.008 * _bump2(x, z, M_X + sg * 0.088, M_Z + 0.014, 0.038)
    y -= 0.005 * _bump2(x, z, M_X, M_Z - 0.036, 0.022)                         # a little chin under the lower lip
    # a fine undulation over the arms (not the face plate): organic, not machined
    far = _sm((math.hypot(x - HC.x, z - HC.z) - 0.12) / 0.06)
    if far > 0:
        y -= 0.0016 * far * _noise.noise(Vector((x * 28, z * 28, 0.3)))
    return y

# ---------------------------------------------------------------- the lips
W_UP, W_LO = 0.0135, 0.0155            # lip widths (parting to the vermilion border), upper / lower
LH_UP, LH_LO = 0.0095, 0.0125          # how far each lip rolls forward
def lip_w(up, th): return (W_UP if up else W_LO) * (1 - 0.45 * abs(math.cos(th)) ** 4)
def lip_h(up, th): return (LH_UP if up else LH_LO) * (1 - 0.6 * abs(math.cos(th)) ** 3)
def lip_g(u):
    """the lip's roll: forward offset (x lip height) at u = distance from the parting / lip width"""
    if u < 0.38: return 0.45 + 0.55 * math.sin(math.pi / 2 * u / 0.38)
    if u < 1.0: return math.cos(math.pi / 2 * (u - 0.38) / 0.62) ** 1.25
    if u < 1.3: return -0.1 * math.sin(math.pi * (u - 1.0) / 0.3)             # the crease at the border
    return 0.0
U_LIP = [0.0, 0.07, 0.16, 0.27, 0.38, 0.5, 0.62, 0.74, 0.86, 1.0, 1.1, 1.2, 1.32, 1.46]
def teeth_zone(x): return _fall(abs(x - M_X), 0.024)

# ---------------------------------------------------------------- rays from the parting to the rim
N_A, K_OUT, K_BACK = 240, 52, 20
def ray_thetas():
    """ray angles on the parting (theta: 0 = his left corner, pi/2 = upper middle). Each half gets N_A/2 rays, spaced by a
    blend of angle and rim arc length so the long star points get their share; 0 and pi are exact (the corners)."""
    out = []
    for lo, hi in ((0.0, math.pi), (math.pi, 2 * math.pi)):
        ts = np.linspace(lo, hi, 2001)
        q = []
        for t in ts:
            dx, dz = mrot(math.cos(t), math.sin(t))
            s, j, u = _ray_hit(INL, np.array([M_X - HC.x, M_Z - HC.z]), np.array([dx, dz]))
            q.append(INL[j] + (np.roll(INL, -1, 0)[j] - INL[j]) * u)
        q = np.array(q)
        arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        bl = 0.6 * (ts - lo) / (hi - lo) + 0.4 * arc / arc[-1]
        out += list(np.interp(np.linspace(0, 1, N_A // 2 + 1)[:-1], bl, ts))
    return out
THETAS = ray_thetas()

def slit_pt(th):
    """the parting's point for ray th (x, z) and whether it is the upper lip"""
    up = math.sin(th) > 1e-9 or abs(th) < 1e-9 or abs(th - math.pi) < 1e-9
    b = SLIT_B
    tz = teeth_zone(M_X + MOUTH_W * math.cos(th))
    if math.sin(th) > 0: b += 0.0032 * tz                                        # the upper lip lifts over the buck teeth
    dx, dz = mrot(MOUTH_W * math.cos(th), b * math.sin(th))
    return M_X + dx, M_Z + dz

def build_head():
    hp = Part("head", [SKIN, LIPS, MOUTH])
    rows_xyz = []                 # front rows (ring index -> list over rays), as Vectors
    meta = {}                     # (ring, ray) -> (u, d, upper)
    Q = []                        # inner-outline point per ray (x, z) and its normal, phi
    for th in THETAS:
        dx, dz = mrot(math.cos(th), math.sin(th))
        # aim each ray from its slit point at where the centre ray hits (keeps rays straight and non-crossing)
        s2, j2, u2 = _ray_hit(INL, np.array([M_X - HC.x, M_Z - HC.z]), np.array([dx, dz]))
        qi = INL[j2] + (np.roll(INL, -1, 0)[j2] - INL[j2]) * u2
        nn = NRM[j2] + (np.roll(NRM, -1, 0)[j2] - NRM[j2]) * u2; nn /= np.linalg.norm(nn)
        Q.append((Vector((qi[0] + HC.x, 0, qi[1] + HC.z)), Vector((nn[0], 0, nn[1])), math.atan2(qi[1], qi[0])))
    NR = 0
    for k in range(len(U_LIP) + K_OUT):
        row = []
        for a, th in enumerate(THETAS):
            up = math.sin(th) >= 0 if a not in (0, N_A // 2) else True
            sx, sz = slit_pt(th)
            q, nn, phi = Q[a]
            dvec = Vector((q.x - sx, 0, q.z - sz)); L = dvec.length; dvec /= L
            W = lip_w(up, th)
            if k < len(U_LIP):
                u = U_LIP[k]; d = W * u
            else:
                d0 = W * U_LIP[-1]
                v = (k - len(U_LIP) + 1) / K_OUT
                d = d0 + (L - d0) * v ** 1.3; u = d / W
            x, z = sx + dvec.x * d, sz + dvec.z * d
            y = dome_y(x, z)
            if k == len(U_LIP) + K_OUT - 1: x, z = q.x, q.z; y = dome_y(x, z)
            lf = lip_h(up, th) * lip_g(u)
            if not up:                                                   # the lower lip tucks back under the buck teeth
                tz = teeth_zone(x) * _fall(max(0.0, u - 0.2), 1.2)
                lf -= 0.0068 * tz; z -= 0.0012 * tz
            y -= lf * _sm(1.0 - (d - 0.026) / 0.02) if d > 0.026 else lf
            kl = len(U_LIP) + K_OUT - 1
            y = y + (features(x, z, y) - y) * _sm((kl - k) / 3.0)          # features fade out at the seam ring
            row.append(Vector((x, y, z)))
            meta[(k, a)] = (u, d, up)
        rows_xyz.append(row)
    NFR = len(rows_xyz)                     # front rings; the last is the seam ring at the inner outline
    # the rim, front edge -> back edge, bulging out to the true outline
    rim = []
    for b_ in range(1, 8):
        beta = math.pi * b_ / 8
        row = []
        for a in range(N_A):
            q, nn, phi = Q[a]
            th = th_of(phi); rr = rr_of(phi)
            yc = HC.y + (-th + 0.9 * th) / 2; h = (th + 0.9 * th) / 2
            p = q + nn * rr * math.sin(beta)
            row.append(Vector((p.x, yc - h * math.cos(beta), p.z)))
        rim.append(row)
    back = []
    for b_ in range(K_BACK):
        t = 1.0 - (b_ / K_BACK) ** 0.9 * 0.985
        row = []
        for a in range(N_A):
            q = Q[a][0]
            x = HC.x + (q.x - HC.x) * t; z = HC.z + (q.z - HC.z) * t
            row.append(Vector((x, back_y(x, z), z)))
        back.append(row)
    # mouth bag: from the parting back into the head, lips colour for two rings, then dark; closes at a pole
    BAG = [(0.985, 0.0035, 0.0035), (0.965, 0.0075, 0.008), (0.94, 0.012, 0.0145), (0.90, 0.019, 0.023), (0.84, 0.025, 0.034),
           (0.75, 0.028, 0.048), (0.63, 0.029, 0.064), (0.48, 0.025, 0.078), (0.30, 0.016, 0.090)]
    bag = []
    for ka, bb, dy in BAG:
        row = []
        for a, th in enumerate(THETAS):
            s0 = rows_xyz[0][a]
            bz = bb * (1.0 + (0.18 if math.sin(th) < 0 else 0.0) * _sm(dy / 0.015))
            dx, dz = mrot(MOUTH_W * ka * math.cos(th), bz * math.sin(th) + (SLIT_B * math.sin(th)))
            row.append(Vector((M_X + dx, s0.y + dy, M_Z + dz)))
        bag.append(row)
    bag_pole = Vector((M_X, rows_xyz[0][N_A // 4].y + 0.095, M_Z))
    # ---- faces. Front: ring k -> k+1 outward. Winding so the normal faces -Y (toward the viewer)
    nlip = len(U_LIP)
    # Rings 0-2 sit behind the vermilion border (inside the mouth): dark, so an open
    # jaw reads as a cavity, not as magenta skin. 3-8 stay lips, 9+ skin.
    def mat_front(i, j):
        return MOUTH if i < 3 else (LIPS if i < 9 else SKIN)
    R = hp.grid(rows_xyz, SKIN, True, matfn=mat_front, flip=True)
    Rr = hp.grid([R[-1]] + rim, SKIN, True, flip=True)
    Rb = hp.grid([Rr[-1]] + back, SKIN, True, flip=True)
    hp.fan(Rb[-1], Vector((HC.x, HC.y + B_B, HC.z)), SKIN, flip=True)
    Rg = hp.grid([R[0]] + bag, MOUTH, True, matfn=lambda i, j: LIPS if i == 1 else MOUTH, flip=False)
    hp.fan(Rg[-1], bag_pole, MOUTH, flip=False)
    o = hp.done()
    # per-vertex data for the face rig: ring, ray, u (lip coordinate), upper; region tags
    me = o.data
    def fattr(n):
        return me.attributes.new(n, "FLOAT", "POINT")
    A_u, A_up, A_ring, A_th, A_reg = fattr("pk_u"), fattr("pk_up"), fattr("pk_ring"), fattr("pk_th"), fattr("pk_reg")
    vi = 0
    for k in range(NFR):
        for a in range(N_A):
            u, d, up = meta[(k, a)]
            A_u.data[vi].value = u; A_up.data[vi].value = 1.0 if up else 0.0; A_ring.data[vi].value = k
            A_th.data[vi].value = THETAS[a]; A_reg.data[vi].value = 1.0              # 1 front, 2 rim, 3 back, 4 bag
            vi += 1
    for k in range(7 * N_A): A_reg.data[vi].value = 2.0; A_ring.data[vi].value = NFR + k // N_A; vi += 1
    for k in range(K_BACK * N_A): A_reg.data[vi].value = 3.0; A_ring.data[vi].value = NFR + 7 + k // N_A; vi += 1
    A_reg.data[vi].value = 3.0; vi += 1                                                # back pole
    for k in range(len(BAG) * N_A):
        a = k % N_A; th = THETAS[a]
        A_reg.data[vi].value = 4.0; A_ring.data[vi].value = -1 - k // N_A; A_th.data[vi].value = th
        A_up.data[vi].value = 1.0 if (math.sin(th) >= 0 and a != N_A // 2) or a == 0 else 0.0
        vi += 1
    A_reg.data[vi].value = 4.0; A_ring.data[vi].value = -10; vi += 1                   # bag pole
    assert vi == len(me.vertices), (vi, len(me.vertices))
    return o, NFR
HEAD, HEAD_NFR = build_head()
bpy.context.view_layer.update()
print("HEAD skin: %d verts, %d tris (front rings %d)" % (len(HEAD.data.vertices), tris_of(HEAD), HEAD_NFR))

def face_y(x, z):
    """y of the head's front surface at (x, z) (ray from the front)"""
    ok, loc, _, _ = HEAD.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
    assert ok, "face ray missed at %.3f %.3f" % (x, z)
    return loc.y
def head_hit(x, z, back=False):
    """(point, normal) on the head's front (or back) surface at (x, z)"""
    o_ = Vector((x, 1.0 if back else -1.0, z)); d = Vector((0, -1 if back else 1, 0))
    ok, loc, nrm, _ = HEAD.ray_cast(o_, d)
    return (loc, nrm) if ok else (None, None)

def _part_y():
    me = HEAD.data; au = me.attributes["pk_ring"].data; ar = me.attributes["pk_reg"].data
    best = None
    for v in me.vertices:
        if ar[v.index].value == 1.0 and au[v.index].value == 0.0 and v.co.z > M_Z:
            if best is None or abs(v.co.x - M_X) < abs(best.x - M_X): best = v.co.copy()
    return best.y
SLIT_Y = _part_y()                                     # the y of the lips' parting, mid-mouth
MOUTH_C = Vector((M_X, dome_y(M_X, M_Z), M_Z))
MY = MOUTH_C.y

# ---------------------------------------------------------------- eyes: sclera / iris / pupil, socket, lids
IRIS = mat("iris", "2fc8d6", 0.25)
EYELINER = PUPIL
def build_eye(s_):
    c, r = EYES[s_]
    sg = 1 if s_ == "L" else -1
    g = Vector((0.08 * sg, -1.0, 0.04)).normalized()                       # a slight wall-eye (old pupils)
    M = frame_to(c, g)
    ANG = [0, 5, 10, 15, 19.5, 23, 26.5, 30, 33, 35, 37, 40, 45, 50, 56, 62, 69, 76, 84, 92, 101, 110, 120, 130, 141, 152, 164, 175]
    rows = []
    for a in ANG[1:]:
        ar = math.radians(a)
        k = r * (1.0 + 0.04 * _sm(1 - a / 38.0) - (0.012 if a < 20 else 0.0) * _sm(1 - a / 20.0))   # corneal bulge, pupil inset
        rows.append([M @ Vector((k * math.sin(ar) * math.cos(2 * math.pi * j / 48), k * math.sin(ar) * math.sin(2 * math.pi * j / 48), k * math.cos(ar))) for j in range(48)])
    p = Part("eye_" + s_, [WHITE, IRIS, PUPIL])
    def mf(i, j):
        a = ANG[i + 1]
        return PUPIL if a <= 19.5 else (IRIS if a <= 33 else (PUPIL if a <= 37 else WHITE))
    R = p.grid(rows, WHITE, True, matfn=mf, flip=False)
    p.fan(R[0], M @ Vector((0, 0, r * 1.028)), PUPIL, flip=True)
    p.fan(R[-1], M @ Vector((0, 0, -r)), WHITE, flip=False)
    o = p.done(recalc=True)
    return o
def build_lid(s_, upper):
    """a lid shell round the eye centre (rotation axis = world X). psi: 0 = straight forward (-Y), 90 = up, 180 = back"""
    c, r = EYES[s_]
    if upper: p0, p1, Ri, Ro, mg = 24.0, 200.0, 1.068, 1.105, 0.055
    else: p0, p1, Ri, Ro, mg = -42.0, -200.0, 1.022, 1.055, 0.04
    sgn = 1 if upper else -1
    ETA = [-86 + 172 * k / 40 for k in range(41)]
    def pt(R_, psi, eta):
        ps, et = math.radians(psi), math.radians(eta)
        return c + Vector((R_ * r * math.sin(et), -R_ * r * math.cos(et) * math.cos(ps), R_ * r * math.cos(et) * math.sin(ps)))
    steps = max(8, int(abs(p1 - p0) / 7))
    PS = [p0 + (p1 - p0) * k / steps for k in range(steps + 1)]
    def thick(psi):                                    # the tarsal plate: thicker near the margin
        return Ro + mg * _fall(abs(psi - p0), 30.0)
    outer = [[pt(thick(ps), ps, e) for e in ETA] for ps in PS]
    inner = [[pt(Ri, ps, e) for e in ETA] for ps in PS]
    # the rolled margin: half-round from the outer to the inner surface, bulging past p0
    marg = []
    for k in range(1, 6):
        gm = math.pi * k / 6
        Rm = (thick(p0) + Ri) / 2 + (thick(p0) - Ri) / 2 * math.cos(gm)
        marg.append([pt(Rm, p0 - sgn * 2.6 * math.sin(gm), e) for e in ETA])
    nm = "lidU_" if upper else "lidL_"
    p = Part(nm + s_, [SHADOW, EYELINER])
    rows = outer[::-1] + marg + inner
    nout = len(outer)
    def mf(i, j):
        if i >= nout - 4 and i < nout + len(marg) + 1: return EYELINER       # black liner along the margin
        return SHADOW
    p.grid(rows, SHADOW, False, matfn=mf)
    o = p.done(recalc=False)
    orient_out(o, c, r * (Ri + 0.5 * (Ro - Ri)))
    return o
for s_ in ("L", "R"):
    build_eye(s_)
    build_lid(s_, True); build_lid(s_, False)

def build_socket_ring(s_):
    """a fleshy rolled rim round the eye where the skin meets the lid shells (supervisor: the lid / cheek seam was ragged):
    traced where the skin passes behind the lids' sphere, a half-round tube laid over that line"""
    c, r = EYES[s_]
    pts = []
    for k in range(96):
        a = 2 * math.pi * k / 96
        Rs = r * (1.08 + 0.03 * math.sin(a))
        rho = Rs * 0.995; hit = None
        while rho > 0.75 * r:
            x, z = c.x + rho * math.cos(a), c.z + rho * math.sin(a)
            loc, _ = head_hit(x, z)
            ys = c.y - math.sqrt(max(0.0, Rs * Rs - rho * rho)) if rho < Rs else c.y
            if loc is not None and loc.y >= ys - 0.0004: hit = Vector((x, (loc.y + ys) * 0.5, z)); break
            rho -= 0.004 * r
        pts.append(hit if hit else c + Vector((math.cos(a), 0, math.sin(a))) * Rs)
    # smooth the traced line (the skin grid's facets made it wobble)
    for _ in range(4):
        pts = [pts[i - 1] * 0.25 + pts[i] * 0.5 + pts[(i + 1) % len(pts)] * 0.25 for i in range(len(pts))]
    pts = pts + [pts[0]]
    p = Part("socket_" + s_, [SKIN])
    rows = []
    n = len(pts) - 1
    for i, q in enumerate(pts):
        T = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
        out = (q - c).normalized()
        B = T.cross(out).normalized()
        out = B.cross(T).normalized()
        tr = 0.085 * r * (1.0 + 0.15 * _sm(0.5 + (c.z - q.z) / r))
        rows.append([q + out * (math.cos(2 * math.pi * j / 12) + 0.15) * tr + B * math.sin(2 * math.pi * j / 12) * tr for j in range(12)])
    p.grid(rows, SKIN, True)
    o = p.done(recalc=True)
    return o
for s_ in ("L", "R"): build_socket_ring(s_)

# ---------------------------------------------------------------- teeth, gums, tongue
TOOTH_W = mat("teeth", "fff6dc", 0.25)
GUM = mat("gums", "e0557a", 0.45)
def tooth_proto(hw, hh, ht, bow=0.0016, chip=0.0, lean=0.0):
    def shape(p):
        x, y, z = p
        y -= bow * (1 - (x / hw) ** 2)                                   # a convex front
        if chip > 0 and x > hw * 0.35 and z < -hh * 0.75:                # a chipped corner
            z += chip * _sm((x - hw * 0.35) / (hw * 0.6))
        return (x, y, z)
    return P_superbox(hw, ht, hh, n=3.2, nu=20, nv=14, shape=shape)
def build_teeth():
    up = Part("teeth", [TOOTH_W, GUM])
    lo = Part("teeth_low", [TOOTH_W, GUM])
    sy = SLIT_Y
    # the buck teeth: big, a gap between, splayed a touch, his right one chipped
    for k, sg in enumerate((1, -1)):
        P = tooth_proto(0.0079, 0.0152, 0.0032, chip=0.0028 if sg < 0 else 0.0)
        # the incisal edge rests in front of the lower lip, 1.25 cm under the parting; the root leans back under the upper lip
        Mt = Matrix.Translation((M_X + sg * TEETH_X, sy - 0.0003, M_Z + 0.0027)) @ \
             Matrix.Rotation(math.radians(-21), 4, "X") @ Matrix.Rotation(math.radians(3.5 * sg), 4, "Y") @ \
             Matrix.Rotation(math.radians(-5 * sg), 4, "Z")
        if sg < 0: Mt = Mt @ Matrix.Scale(-1, 4, (1, 0, 0))
        up.proto(P, Mt, TOOTH_W)
    # upper side teeth along the arch, set back
    for sg in (1, -1):
        for k, (dx, back, hw, hh) in enumerate(((0.0215, 0.0045, 0.0058, 0.0105), (0.031, 0.0095, 0.005, 0.0095), (0.039, 0.016, 0.0048, 0.0085))):
            P = tooth_proto(hw, hh, 0.0033)
            Mt = Matrix.Translation((M_X + sg * dx, sy + 0.004 + back, M_Z + 0.006)) @ Matrix.Rotation(math.radians(-sg * (20 + 18 * k)), 4, "Z")
            up.proto(P, Mt, TOOTH_W)
    # lower teeth: a small row behind the lower lip (jaw)
    for sg in (1, -1):
        for k, (dx, back) in enumerate(((0.0052, 0.0175), (0.0148, 0.0185), (0.0238, 0.0212), (0.0318, 0.026))):
            P = tooth_proto(0.0044, 0.0038, 0.0026, bow=0.0008)
            x_ = M_X + sg * dx
            Mt = Matrix.Translation((x_, sy + back, M_Z + 0.07 * (x_ - M_X) - 0.0076)) @ Matrix.Rotation(math.radians(-sg * (8 + 16 * k)), 4, "Z") @ \
                 Matrix.Rotation(math.radians(8), 4, "X")
            lo.proto(P, Mt, TOOTH_W)
    # gums: arched rolls along the tooth roots
    def gum_arch(part, z, back0, rad, up_):
        pts = []
        for k in range(29):
            t = -1 + 2 * k / 28
            x = M_X + t * 0.043
            yb = sy + back0 + 0.022 * t * t
            pts.append(Vector((x, yb, z)))
        F = ptframes(pts, (0, 0, 1))
        rows = tube_rows(pts, F, 12, lambda i, a: rad * (1 - 0.35 * abs(-1 + 2 * i / 28) ** 3))
        R = part.grid(rows, GUM, True)
        part.fan(R[0], pts[0], GUM, flip=True); part.fan(R[-1], pts[-1], GUM)
    gum_arch(up, M_Z + 0.0115, 0.0125, 0.0062, True)
    gum_arch(lo, M_Z - 0.0122, 0.0205, 0.0042, False)
    return up.done(recalc=True), lo.done(recalc=True)
build_teeth()
TZ = M_Z - 0.0115                                       # the tongue's middle height
TONGUE_C = Vector((M_X + 0.003, SLIT_Y + 0.05, TZ))
TONGUE_PTS = [Vector((M_X + 0.003, SLIT_Y + y, TZ)) for y in (0.078, 0.059, 0.04, 0.021)]   # root .. tip (the chain's joints)
def build_tongue():
    p = Part("tongue", [TONGUE])
    rows = []
    NS = 28
    for k in range(25):
        t = k / 24                                                      # 0 root .. 1 tip
        y = SLIT_Y + 0.08 - 0.06 * t
        w = 0.022 * (0.82 + 0.18 * math.sin(math.pi * min(1, t * 1.3))) * (1 - _sm((t - 0.78) / 0.22) * 0.55)
        h = 0.0085 * (1 - 0.35 * t) * (1 - _sm((t - 0.85) / 0.15) * 0.5)
        if t > 0.96: w *= 0.6; h *= 0.6
        row = []
        for j in range(NS):
            a = 2 * math.pi * j / NS
            cx, cz = math.cos(a), math.sin(a)
            x = w * math.copysign(abs(cx) ** 0.75, cx)
            z = h * math.copysign(abs(cz) ** 0.9, cz)
            if cz > 0: z -= 0.0022 * _fall(abs(x), w * 0.35) * (0.4 + 0.6 * t)      # the groove down the middle
            row.append(Vector((M_X + 0.003 + x, y, TZ + z - 0.003 * t * t)))
        rows.append(row)
    R = p.grid(rows, TONGUE, True)
    p.fan(R[0], Vector((M_X + 0.003, SLIT_Y + 0.082, TZ)), TONGUE, flip=True)
    p.fan(R[-1], Vector((M_X + 0.003, SLIT_Y + 0.0185, TZ - 0.003)), TONGUE)
    return p.done(recalc=True)
build_tongue()

# ---------------------------------------------------------------- piercings: lip ring (lower lip, his right), eyebrow barbells
LIPRING_C = Vector((M_X - 0.022, 0, M_Z - 0.009))
def build_piercings():
    """the lip ring (user: "Look at mouth rings online"; bodycandy / monsterpiercing / painfulpleasures): a hoop that pierces
    the lower lip a few mm under the vermilion border, off centre over his right canine, runs up through the lip into the
    mouth and wraps back over the lip's top edge: ring plane front-to-back, about half inside the mouth, snug on the lip"""
    p = Part("lipring", [METAL])
    x = LIPRING_C.x
    zp = M_Z + 0.07 * (x - M_X)                                    # the parting here (the mouth's tilt)
    zc = zp - 0.0078                                               # hoop centre: inside the lip, 7.8 mm under the parting
    yf = face_y(x, zc)                                             # the lower lip's front there
    R, rw = 0.0086, 0.00135
    yc = yf + 0.0052
    P = P_torus(R, rw, 40, 10)
    p.proto(P, Matrix.Translation((x, yc, zc)) @ Matrix.Rotation(math.radians(90), 4, "Y") @ Matrix.Rotation(math.radians(8), 4, "X"), METAL)
    LIPRING_C.y = yc; LIPRING_C.z = zc
    p.done(recalc=True)
    b = Part("brow_studs", [METAL])
    ball = P_superbox(0.0052, 0.0052, 0.0052, n=2.0, nu=16, nv=10)
    bar = P_lathe([(0.0016, -0.006), (0.0016, 0.006)], 8)
    for k, (x, z) in enumerate(((-0.05, 1.912), (-0.072, 1.898))):
        loc, nrm = head_hit(x, z)
        for dz in (0.0075, -0.0075):
            b.proto(ball, Matrix.Translation(loc + nrm * 0.0035 + Vector((0, 0, dz))), METAL)
        b.proto(bar, Matrix.Translation(loc + nrm * 0.001), METAL)
    b.done(recalc=True)
build_piercings()

# ---------------------------------------------------------------- tape (clear): a conformal strip laid on the head
def tape_strip(part, cx, cz, ang_deg, length, width, lift=0.0035, nl=10, nw=3, back=False):
    a = math.radians(ang_deg)
    t = Vector((-math.cos(a), 0, math.sin(a)))                      # facing him, +x on the viewer's right
    bvec = Vector((math.sin(a), 0, math.cos(a)))
    rows = []
    for i in range(nw + 1):
        row = []
        for j in range(nl + 1):
            q = Vector((cx, 0, cz)) + t * (j / nl - 0.5) * length + bvec * (i / nw - 0.5) * width
            loc, nrm = head_hit(q.x, q.z, back)
            if loc is None: return
            row.append(loc + nrm * lift)
        rows.append(row)
    part.grid(rows, TAPE, False, flip=True)
tp = Part("face_tape", [TAPE])
tape_strip(tp, -0.105, 1.765, -32, 0.05, 0.016)
tape_strip(tp, -0.103, 1.767, 61, 0.044, 0.015, lift=0.0047)
FACE_TAPE = tp.done()

# ---------------------------------------------------------------- mohawk: three rows of lime liberty spikes up the top point
MOHAWK_Z = (1.885, 2.055)
def build_mohawk():
    p = Part("mohawk", [MOHAWK])
    rnd = random.Random(7)
    spikes = []
    for row, (dx, ang, scale, n) in enumerate(((0.0, 0.0, 1.0, 13), (0.016, 24.0, 0.74, 12), (-0.016, -24.0, 0.74, 12))):
        for k in range(n):
            t = (k + 0.5 * (row > 0)) / (n - 0.5)
            z = MOHAWK_Z[0] + (MOHAWK_Z[1] - MOHAWK_Z[0]) * t
            half = (z - HC.z) * math.tan(math.pi / 5) * 0.55                # the top point narrows: keep the side rows on it
            x = dx * min(1.0, half / 0.02) + rnd.uniform(-0.002, 0.002)
            loc, nrm = head_hit(x, z)
            if loc is None: continue
            ln = (0.042 + 0.052 * math.sin(math.pi * min(1.0, 0.15 + t * 0.95))) * scale * rnd.uniform(0.85, 1.12)
            ln *= 1 - 0.45 * _sm((t - 0.7) / 0.3)
            dirn = (nrm * 0.55 + Vector((0, -0.12, 1.0)) * 0.6).normalized()
            dirn = Matrix.Rotation(math.radians(-ang), 3, "Y") @ dirn
            dirn = (dirn + Vector((rnd.uniform(-0.08, 0.08), 0, rnd.uniform(-0.05, 0.05)))).normalized()
            r0 = (0.0105 + 0.004 * scale) * rnd.uniform(0.9, 1.1)
            P = P_cone(r0, ln, sides=10, rings=7, tip_round=0.18, base_in=0.008)
            p.proto(P, frame_to(loc, dirn), MOHAWK)
            spikes.append((loc, dirn, ln))
    return p.done(recalc=True), spikes
MOHAWK_OBJ, MOHAWK_SPIKES = build_mohawk()
mt = Part("mohawk_tape", [TAPE])
tape_strip(mt, 0.004, 1.955, 7, 0.085, 0.017, lift=0.0105)
mt.done()

# ---------------------------------------------------------------- tubercles and yellow spots over the arms, front and back
def head_scatter():
    tub = Part("head_tubercles", [SKIN])
    spt = Part("head_spots", [SPOT])
    rnd = random.Random(11)
    placed = []
    def ok_face(x, z, back):
        if back: return True
        if math.hypot(x - HC.x, z - HC.z) < 0.10: return False             # the face plate
        for c, r in EYES.values():
            if math.hypot(x - c.x, z - c.z) < 1.35 * r: return False
        if abs(x) < 0.04 and z > 1.87: return False                         # the mohawk strip
        if math.hypot(x - M_X, z - M_Z) < 0.095: return False
        return True
    got = {"tub_f": 0, "tub_b": 0, "spot_f": 0, "spot_b": 0}
    PROTOS = {}
    # yellow spots first (random, sparse), then the tubercles in rows along each arm (a starfish's spine rows)
    tries = 0
    while tries < 6000 and (got["spot_f"] < 24 or got["spot_b"] < 22):
        tries += 1
        back = got["spot_f"] >= 24 or (got["spot_b"] < 22 and rnd.random() < 0.5)
        phi = rnd.uniform(-math.pi, math.pi); t = rnd.uniform(0.25, 0.9) ** 0.8
        rr = r_in(phi) * t
        x, z = HC.x + math.cos(phi) * rr, HC.z + math.sin(phi) * rr
        if not ok_face(x, z, back): continue
        if any((x - a) ** 2 + (z - b) ** 2 < 0.034 ** 2 and bk == back for a, b, bk, sp in placed): continue
        loc, nrm = head_hit(x, z, back)
        if loc is None: continue
        rad = rnd.uniform(0.009, 0.019) * (1.0 - 0.35 * t)
        P = P_dome(rad, rad * 0.32, sides=14, rings=3, wobble=0.22, seed=tries)
        spt.proto(P, frame_to(loc - nrm * 0.0008, nrm), SPOT)
        placed.append((x, z, back, rad)); got["spot_b" if back else "spot_f"] += 1
    REJ = [0] * 5
    for back in (False, True):
        for i in range(5):
            ph = math.pi / 2 + 2 * math.pi * i / 5
            d = Vector((math.cos(ph), 0, math.sin(ph))); pp = Vector((-d.z, 0, d.x))
            rtip = r_in(ph)
            rows = (-2, -1, 0, 1, 2) if back else (-1, 0, 1)
            for row in rows:
                s_ = 0.07 + 0.006 * abs(row)
                while s_ < rtip * 0.95:
                    w = 0.0145 * (1.0 - 0.45 * s_ / rtip)
                    q = HC + d * s_ + pp * (row * w * 1.15) + Vector((rnd.uniform(-.002, .002), 0, rnd.uniform(-.002, .002)))
                    s_ += 0.0135 * (1.0 - 0.35 * s_ / rtip) + rnd.uniform(0, 0.003)
                    x, z = q.x, q.z
                    phq = math.atan2(z - HC.z, x - HC.x)
                    if math.hypot(x - HC.x, z - HC.z) > r_in(phq) * 0.94: REJ[0] += 1; continue
                    if not ok_face(x, z, back): REJ[1 + back] += 1; continue
                    if any((x - a) ** 2 + (z - b) ** 2 < (sp + 0.002) ** 2 and bk == back for a, b, bk, sp in placed): REJ[3] += 1; continue
                    loc, nrm = head_hit(x, z, back)
                    if loc is None or abs(nrm.y) < 0.35: REJ[4] += 1; continue
                    t = s_ / rtip
                    rad = (0.0062 if row == 0 else 0.0048) * (1.08 - 0.45 * t) * rnd.uniform(0.85, 1.15)
                    key = round(rad, 3)
                    if key not in PROTOS: PROTOS[key] = P_cone(rad, rad * 1.2, sides=9, rings=3, tip_round=0.55, base_in=0.003)
                    tub.proto(PROTOS[key], frame_to(loc, (nrm + Vector((rnd.uniform(-.12, .12), 0, rnd.uniform(-.12, .12)))).normalized()), SKIN)
                    got["tub_b" if back else "tub_f"] += 1
    print("HEAD scatter:", got, "rejected", REJ)
    return tub.done(recalc=True), spt.done(recalc=True)
head_scatter()

# landmarks for the face rig (head space)
J_HINGE = Vector((0.0, 0.0, 1.745))
HQ = {"mouth": MOUTH_C.copy(), "slit_y": SLIT_Y, "hinge": J_HINGE.copy(), "tongue": [p.copy() for p in TONGUE_PTS],
      "eye_L": EYES["L"][0].copy(), "eye_R": EYES["R"][0].copy(), "eye_r_L": EYES["L"][1], "eye_r_R": EYES["R"][1],
      "lipring": LIPRING_C.copy()}
print("HEAD landmarks: eye L %s r %.3f, eye R %s r %.3f, mouth %s" % (tuple(round(c, 4) for c in EYES["L"][0]), EYES["L"][1],
      tuple(round(c, 4) for c in EYES["R"][0]), EYES["R"][1], tuple(round(c, 4) for c in MOUTH_C)))

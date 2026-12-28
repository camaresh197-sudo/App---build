"""The cat's body from the sheet: rounded cones melted together, marching cubes.  python3 cat_sdf.py OUT.npz
Metres, she faces -Y, x = her left, stands on z = 0. The mouth is built open and closed again by the jaw bone in cat.py."""
import sys
import numpy as np
H = .00215
BOX = (-.095, -.240, -.004), (.095, .505, .450)
def rot(p, c, a): c = np.array(c); p = np.asarray(p, float) - c; s, k = np.sin(a), np.cos(a); return np.stack([p[..., 0], p[..., 1] * k - p[..., 2] * s, p[..., 1] * s + p[..., 2] * k], -1) + c
HINGE = np.array([0, -.168, .310]); OPEN = np.radians(22)
J = dict(root=(0, .150, 0), pelvis=(0, .150, .245), sp1=(0, .085, .255), sp2=(0, .020, .255), sp3=(0, -.045, .252), chest=(0, -.100, .250), neck1=(0, -.122, .285), neck2=(0, -.140, .315), skull=(0, -.158, .345), nose=(0, -.213, .3185))
SIDE = dict(scap=(.022, -.090, .285), shl=(.040, -.112, .205), elb=(.040, -.066, .150), wri=(.034, -.084, .064), paw=(.034, -.096, .020), toe=(.034, -.122, .012), hip=(.030, .150, .240), knee=(.044, .118, .150), hock=(.038, .200, .080), bpaw=(.036, .186, .020), btoe=(.036, .152, .012),
            ear0=(.040, -.146, .372), ear1=(.048, -.147, .394), ear2=(.055, -.148, .416), eye=(.0250, -.1845, .3430))
EAR = [(.0385, -.1440, .3650), (.0560, -.1480, .4185)]
TAIL = [(0, .205, .272), (0, .245, .264), (0, .283, .244), (0, .318, .218), (0, .350, .192), (0, .382, .174), (0, .415, .165), (0, .448, .165), (0, .478, .172)]
def m(p, s): return np.array(p) * [s, 1, 1]
# capsule list: a, b, ra, rb, squash (x scale), blend, group
C = []
def cap(a, b, ra, rb, sq=1.0, k=.018, g="body"): C.append((np.array(a, float), np.array(b, float), ra, rb, sq, k, g))
cap((0, .165, .236), (0, .080, .232), .056, .058, .90, .03); cap((0, .080, .232), (0, -.030, .222), .058, .064, .92, .03); cap((0, -.030, .222), (0, -.100, .228), .064, .054, .90, .03)
cap((0, -.105, .245), (0, -.148, .325), .050, .040, .95, .025); cap((0, -.112, .215), (0, -.118, .262), .044, .040, 1.0, .02)
cap((0, -.146, .349), (0, -.158, .342), .0450, .0430, 1.17, .02, "head"); cap((0, -.170, .330), (0, -.186, .320), .034, .024, 1.05, .016, "head")                                  # skull, face
for s in (1, -1):
    cap(m((.030, -.160, .328), s), m((.023, -.181, .318), s), .026, .0195, 1, .014, "head"); cap(m((.0095, -.196, .3110), s), m((.0118, -.2020, .3085), s), .0145, .0128, 1.08, .008, "head")   # cheeks, whisker pads
    cap(m((.033, -.180, .3585), s), m((.015, -.1905, .3530), s), .0070, .0060, 1, .010, "head")                                                                                      # brow ridge
    cap(m((.024, -.080, .270), s), m(SIDE["shl"], s), .034, .032, .8, .02); cap(m(SIDE["shl"], s), m(SIDE["elb"], s), .030, .023, .8, .018); cap(m(SIDE["elb"], s), m(SIDE["wri"], s), .0215, .0150, .9, .012); cap(m(SIDE["wri"], s), m(SIDE["paw"], s), .0150, .0150, 1, .01); cap(m((.034, -.096, .017), s), m((.034, -.112, .015), s), .0165, .0140, 1.1, .008)
    cap(m((.024, .150, .225), s), m((.038, .125, .165), s), .050, .036, .72, .02); cap(m((.038, .125, .165), s), m(SIDE["hock"], s), .032, .0165, .85, .014); cap(m(SIDE["hock"], s), m(SIDE["bpaw"], s), .0150, .0140, 1, .01); cap(m((.036, .186, .017), s), m((.036, .148, .015), s), .0160, .0145, 1.1, .008)
    for i, x in enumerate((-.0125, -.0043, .0043, .0125)):
        dy = .004 * (abs(x) > .01); cap(m((.034 + x, -.112 + dy, .0125), s), m((.034 + x, -.1235 + dy, .0095), s), .0075, .0070, 1, .003); cap(m((.036 + x, -.0 + .150 + dy, .0125), s), m((.036 + x, .1385 + dy, .0095), s), .0075, .0070, 1, .003)
cap((0, -.188, .3360), (0, -.2045, .3215), .0165, .0095, 1.05, .010, "head"); cap((0, -.2050, .3190), (0, -.2075, .3180), .0068, .0060, 1.35, .005, "head")                          # bridge, nose
for a, b, r0, r1 in zip(TAIL, TAIL[1:], (.020, .019, .018, .017, .016, .015, .014, .012), (.019, .018, .017, .016, .015, .014, .012, .009)): cap(a, b, r0, r1, 1, .012)
for a, b, ra, rb, k in (((0, -.170, .3040), (0, -.1935, .2965), .0200, .0105, .010), ((0, -.1935, .2965), (0, -.2010, .2965), .0105, .0090, .004)): cap(rot(a, HINGE, OPEN), rot(b, HINGE, OPEN), ra, rb, 1.25, k, "jaw")   # lower jaw, hanging open


def grid():
    lo, hi = np.array(BOX[0]), np.array(BOX[1]); n = np.ceil((hi - lo) / H).astype(int); return lo, n
def smin(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)
def rcone(P, a, b, ra, rb, sq):
    q = (P - a) / [sq, 1, 1]; d = (b - a) / [sq, 1, 1]; t = np.clip((q @ d) / (d @ d), 0, 1); return (np.linalg.norm(q - t[..., None] * d, axis=-1) - (ra + (rb - ra) * t)) * min(sq, 1)
def local(D, lo, a, b, r, f):
    i0 = np.maximum(((np.minimum(a, b) - r - lo) / H).astype(int), 0); i1 = np.minimum(((np.maximum(a, b) + r - lo) / H).astype(int) + 2, D.shape); s = tuple(slice(x, y) for x, y in zip(i0, i1))
    if (i1 <= i0).any(): return                                                          # outside the box being built
    P = np.stack(np.meshgrid(*[lo[k] + H * np.arange(i0[k], i1[k]) for k in range(3)], indexing="ij"), -1); D[s] = f(D[s], P)



def eyeframe(s):
    """forward, sideways and up of an eye: turned out a little, outer corner higher"""
    fw = np.array([s * .24, -1, .0]); fw /= np.linalg.norm(fw); rt = np.cross(fw, [0, 0, 1.]); up = np.cross(rt, fw); a = np.radians(-13) * s; return fw, rt * np.cos(a) + up * np.sin(a), up * np.cos(a) - rt * np.sin(a)


def build():
    lo, n = grid(); D = np.full(n, .05, np.float64)
    for a, b, ra, rb, sq, k, g in C:
        if g != "jaw": local(D, lo, a, b, max(ra, rb) * max(sq, 1) + .045, lambda d, P: smin(d, rcone(P, a, b, ra, rb, sq), k))
    JW = np.full(n, .05)
    for a, b, ra, rb, sq, k, g in C:
        if g == "jaw": local(JW, lo, a, b, .06, lambda d, P: smin(d, rcone(P, a, b, ra, rb, sq), k))
    # mouth: scoop the palate and the floor before the jaw joins at the cheeks
    pal = lambda d, P: np.maximum(d, -rcone(P, np.array([0, -.172, .3000]), np.array([0, -.2020, .3000]), .0105, .0080, 1.25)); local(D, lo, np.array([0, -.21, .28]), np.array([0, -.16, .31]), .02, pal)
    q = lambda p: rot(np.array(p), HINGE, OPEN); local(JW, lo, np.array([0, -.21, .26]), np.array([0, -.16, .31]), .03, lambda d, P: np.maximum(d, -rcone(P, q((0, -.172, .3055)), q((0, -.1960, .3035)), .0085, .0055, 1.3)))
    D = smin(D, JW, .004)
    for s in (1, -1):
        # ears: a flattened cone with a scooped front
        a, b = m(EAR[0], s), m(EAR[1], s); d = (b - a) / np.linalg.norm(b - a); f = np.array([s * .22, -.97, .0]); f -= d * (f @ d); f /= np.linalg.norm(f); w = np.cross(d, f)
        def ear(P, r0, r1, th, off, l0=0.0, l1=1.0):
            v = P - a - f * off; t = np.clip((v @ d) / np.linalg.norm(b - a), l0, l1); c = v - (t * np.linalg.norm(b - a))[..., None] * d; r = r0 + (r1 - r0) * t ** 1.25; return (np.sqrt((c @ w) ** 2 + (c @ f / th) ** 2 + (c @ d) ** 2) - r) * th
        local(D, lo, a, b, .05, lambda x, P: smin(x, ear(P, .0265, .0032, .42, 0), .006)); local(D, lo, a, b, .05, lambda x, P: np.maximum(x, -ear(P, .0222, .0018, .52, .0080, .06, .95)))
        e = m(SIDE["eye"], s); fw, rt, up = eyeframe(s)
        local(D, lo, e, e, .03, lambda x, P: smin(x, np.linalg.norm(P - e, axis=-1) - .0143, .007))                                                                                      # lids stand proud of the skull ...
        local(D, lo, e, e, .03, lambda x, P: np.maximum(x, .0129 - np.linalg.norm(P - e, axis=-1)))                                                                                      # ... round the hollow for the eyeball
        def slit(x, P): v = P - e; r = np.linalg.norm(v, axis=-1); az = np.degrees(np.arctan2(v @ rt, v @ fw)); el = np.degrees(np.arcsin(np.clip(v @ up / np.maximum(r, 1e-6), -1, 1))); f = np.sqrt((az / 64) ** 2 + (el / 47) ** 2); return np.where(r < .026, np.maximum(x, (1 - f) * .012), x)
        local(D, lo, e, e, .03, slit)                                                                                                                                                    # almond opening
    pass
    from skimage.measure import marching_cubes
    V, F, _, _ = marching_cubes(D, 0, spacing=(H,) * 3); V = V + lo
    # keep the big piece
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]]]); k, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(V),) * 2)); big = np.bincount(lab).argmax(); F = F[lab[F[:, 0]] == big]; u, i = np.unique(F, return_inverse=True); return V[u], i.reshape(-1, 3)


def bones():
    """name, parent, head, tail, radius used for the weights"""
    B = []; a = B.append
    a(("cat_root", "Root", (0, .150, 0), (0, .230, 0), 0)); a(("cat_pelvis", "cat_root", (0, .175, .250), (0, .110, .250), .058)); a(("cat_spine_1", "cat_pelvis", (0, .110, .250), (0, .050, .250), .058)); a(("cat_spine_2", "cat_spine_1", (0, .050, .250), (0, -.010, .247), .060)); a(("cat_spine_3", "cat_spine_2", (0, -.010, .247), (0, -.060, .245), .062)); a(("cat_chest", "cat_spine_3", (0, -.060, .245), (0, -.115, .250), .058))
    a(("cat_neck_1", "cat_chest", (0, -.110, .262), (0, -.130, .295), .046)); a(("cat_neck_2", "cat_neck_1", (0, -.130, .295), (0, -.145, .325), .042)); a(("cat_head", "cat_neck_2", (0, -.145, .325), (0, -.200, .335), .046)); a(("cat_jaw", "cat_head", tuple(HINGE), (0, -.203, .293), 0))
    a(("cat_tongue_1", "cat_jaw", (0, -.172, .302), (0, -.188, .301), 0)); a(("cat_tongue_2", "cat_tongue_1", (0, -.188, .301), (0, -.202, .300), 0)); a(("cat_belly", "cat_spine_2", (0, .030, .200), (0, .030, .150), 0)); a(("cat_ruff", "cat_neck_1", (0, -.140, .255), (0, -.160, .190), 0))
    for i in range(8): a(("cat_tail_%d" % (i + 1), "cat_tail_%d" % i if i else "cat_pelvis", TAIL[i], TAIL[i + 1], .019 - .001 * i))
    for s, sx in (("l", 1), ("r", -1)):
        S = {k: tuple(m(v, sx)) for k, v in SIDE.items()}; e = np.array(S["eye"])
        for n, p, h, t, r in (("cat_scapula", "cat_chest", "scap", "shl", .030), ("cat_upperarm", "cat_scapula", "shl", "elb", .026), ("cat_forearm", "cat_upperarm", "elb", "wri", .019), ("cat_paw", "cat_forearm", "wri", "paw", .015), ("cat_toe", "cat_paw", "paw", "toe", .015),
                              ("cat_thigh", "cat_pelvis", "hip", "knee", .042), ("cat_shin", "cat_thigh", "knee", "hock", .024), ("cat_foot", "cat_shin", "hock", "bpaw", .015), ("cat_btoe", "cat_foot", "bpaw", "btoe", .015), ("cat_ear", "cat_head", "ear0", "ear1", 0), ("cat_eartip", "cat_ear", "ear1", "ear2", 0)): a((n + "_" + s, p + ("" if p in ("cat_chest", "cat_pelvis", "cat_head") else "_" + s), S[h], S[t], r))
        a(("cat_eye_" + s, "cat_head", tuple(e), tuple(e + [0, -.03, 0]), 0)); a(("cat_lidup_" + s, "cat_head", tuple(e), tuple(e + [0, -.02, .012]), 0)); a(("cat_lidlow_" + s, "cat_head", tuple(e), tuple(e + [0, -.02, -.012]), 0))
    return B


if __name__ == "__main__":
    V, F = build(); H = .00115; BOX = (-.085, -.235, .255), (.085, -.030, .435); HV, HF = build(); B = bones(); print("CAT raw", len(V), len(F), "min", V.min(0).round(3), "max", V.max(0).round(3), "bones", len(B))
    np.savez(sys.argv[1], V=V, F=F, HV=HV, HF=HF, bn=[b[0] for b in B], bp=[b[1] for b in B], bh=np.array([b[2] for b in B], float), bt=np.array([b[3] for b in B], float), brad=np.array([b[4] for b in B], float), br=np.zeros(len(B)), hinge=HINGE, open=OPEN)

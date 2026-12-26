"""El-Taquito Hombre: skeleton + atlas layout. y up, +z front, +x his left, metres, all bones axis-aligned at rest."""
import numpy as np
HIP, WAIST, BOW, MOUTH, EYE = .84, .842, 1.372, 1.468, 1.690
SH, EL, WR = np.array((.150, 1.268, .0)), np.array((.385, 1.120, .0)), np.array((.660, 1.105, .02))
TH, KN, AN, TO = np.array((.112, .835, .0)), np.array((.232, .570, .012)), np.array((.268, .115, .0)), np.array((.327, .035, .110))
EYEC = np.array((.062, EYE, .108)); EYER = .058
YAW = 28.0                                            # boots turned out, as in the drawing
lerp = lambda a, b, t: a + (b - a) * t
J = [("Root", None, (0, 0, 0)), ("hips", "Root", (0, HIP, 0)), ("tail", "hips", (0, .72, 0)), ("spine", "hips", (0, .97, 0)), ("chest", "spine", (0, 1.10, 0)), ("chest_up", "chest", (0, 1.23, 0)),
     ("neck", "chest_up", (0, 1.335, 0)), ("head", "neck", (0, 1.42, 0)), ("jaw", "head", (0, 1.520, .0)), ("tongue.1", "jaw", (0, 1.452, .055)), ("tongue.2", "tongue.1", (0, 1.454, .080)), ("tongue.3", "tongue.2", (0, 1.455, .102)),
     ("filling", "head", (0, 1.93, 0)), ("hat", "head", (0, 1.875, 0)), ("bow", "chest_up", (0, BOW, .130)), ("vest.B", "chest_up", (0, 1.22, -.13)), ("holster", "hips", (-.150, WAIST + .01, .03))]
FING = {"index": ((.098, .042, .004), 17), "middle": ((.107, .000, .006), 0), "pinky": ((.096, -.041, .004), -17)}; FL = (.042, .030, .027)
THUMB = ((.040, .040, .016), (.62, .74, .26), (.036, .030, .026))
def finger(n):
    """joint positions (local to the wrist, left hand) + tip"""
    if n == "thumb": b, d, L = np.array(THUMB[0]), np.array(THUMB[1]), THUMB[2]; d = d / np.linalg.norm(d); return [b, b + d * L[0], b + d * (L[0] + L[1]), b + d * sum(L)]
    b, a = FING[n]; p = [np.array(b)]; c = 0
    for l in FL: c += 7; r, k = np.radians(a), np.radians(c); p.append(p[-1] + l * np.array((np.cos(k) * np.cos(r), np.cos(k) * np.sin(r), np.sin(k))))
    return p
STR = np.array([(.004, .012, .012), (.045, -.006, .024), (.092, -.018, .018), (.136, -.006, .000), (.166, .030, -.014), (.178, .070, -.020), (.166, .104, -.020), (.146, .112, -.016)]) + np.array((0, 1.548, .140))   # moustache centre line, left half
for q, s in (("L", 1), ("R", -1)):
    m = lambda p: tuple(np.array(p) * (s, 1, 1))
    J += [("shoulder." + q, "chest_up", m((.03, 1.262, 0))), ("upperarm." + q, "shoulder." + q, m(SH)), ("upperarm_twist." + q, "upperarm." + q, m(lerp(SH, EL, .5))), ("forearm." + q, "upperarm." + q, m(EL)), ("forearm_twist." + q, "forearm." + q, m(lerp(EL, WR, .5))), ("hand." + q, "forearm." + q, m(WR))]
    for f in ("thumb", "index", "middle", "pinky"):
        for k, p in enumerate(finger(f)[:3]): J.append((f"{f}.{k+1}.{q}", f"hand.{q}" if k == 0 else f"{f}.{k}.{q}", m(WR + p)))
    J += [("thigh." + q, "hips", m(TH)), ("shin." + q, "thigh." + q, m(KN)), ("foot." + q, "shin." + q, m(AN)), ("toe." + q, "foot." + q, m(TO)),
          ("eye." + q, "head", m(EYEC)), ("lidU." + q, "head", m(EYEC)), ("lidL." + q, "head", m(EYEC)), ("stache.1." + q, "head", m(STR[1])), ("stache.2." + q, "stache.1." + q, m(STR[3])), ("stache.3." + q, "stache.2." + q, m(STR[5])), ("vest." + q, "chest_up", m((.125, 1.22, .03)))]
BN = [j[0] for j in J]; BI = {n: i for i, n in enumerate(BN)}; NB = len(BN); POS = {j[0]: np.array(j[2], float) for j in J}; PAR = {j[0]: j[1] for j in J}
# cloth atlas (pixels in 2048: x0, y0, x1, y1; y down)
RECT = dict(hat=(0, 0, 1024, 768), vest=(1024, 0, 2048, 512), lining=(1024, 512, 1536, 768), boot=(1536, 512, 2048, 1024), leather=(1024, 768, 1536, 1024), eye=(0, 768, 512, 1280), stache=(512, 768, 1024, 1024), glove=(512, 1024, 1024, 1536),
            meat=(1024, 1024, 1280, 1280), lettuce=(1280, 1024, 1536, 1280), bed=(1536, 1024, 1792, 1280), bow=(1792, 1024, 2048, 1280), mouth=(1024, 1280, 1280, 1536), tongue=(1280, 1280, 1408, 1408), teeth=(1408, 1280, 1536, 1408), cheese=(1280, 1408, 1408, 1536), gold=(1408, 1408, 1536, 1536),
            limb=(1536, 1280, 2048, 1408), white=(1536, 1408, 1792, 1536), sole=(1792, 1408, 2048, 1536), wrap=(0, 1536, 2048, 2048))

"""Their idle and jump, posed together.  pose("idle:T") T = 0..1 round 4 seconds; pose("jump:S") S = seconds, 0 stand, OFF leaves the ground, TOP, ON lands, END stands again; pose("fall:T") hangs in the air, a loop.
In the air everything is given from the point under him that the game lifts; lift(S) is the height used in the pictures. Needs posing.use(arm)."""
import math
import numpy as np
from posing import *
import cat_gait, man_gait
import cat_frame as cf
IDLE = 4.0; OFF, TOP, AIR, ON, END = .18, .64, .86, 1.10, 1.64; HIGH = 1.5
lift = lambda s: HIGH * max(0., 1 - ((s - TOP) / (TOP - OFF)) ** 2) if OFF < s < ON else 0.
_T = np.array(cf.TAIL)[:, 1:]; TAIL0 = np.degrees([cat_gait.ang(b - a) for a, b in zip(_T, _T[1:])]); UPTAIL = tuple(TAIL0 + np.cumsum([34, 30, 24, 14, 4, -6, -12, -16]))
# him: pelvis x y z (metres; y = forward), pitch roll yaw; spine, neck, head turns; feet (forward, height, heel up, out, yaw); arms (upper arm forward of hanging, elbow, out, forearm in, shoulder down); fingers; pack; hair up; eyes
MAN = dict(p=(0, 0, -.014), pr=(0, 0, 0), sp=(2, 0, 0), nk=(0, 0, 4), hd=(0, 0, 5), lf=(.03, 0, 0, -.052, 9), rf=(-.04, 0, 0, -.052, 13), la=(3, 17, .18, -.03, 7), ra=(-1, 19, .18, -.03, 7), cu=(13, 13), pk=(0, 0), hr=(0,), ey=(0, 0))
# her: forward and up, pitch (nose down > 0), roundness of the back, longer back; feet (forward, height, foot turn, toe turn); neck, head; tail angles; neck and head to the side, ears back
CAT = dict(b=(0, -.004), bp=(0, 2, 0), fl=(0, 0, 0, 0), fr=(0, 0, 0, 0), hl=(0, 0, 0, 0), hr=(0, 0, 0, 0), nh=(0, -8), tl=UPTAIL, tz=(0, 0), sd=(-8, -12, 0), er=(0, 0))


def man(K, toe=None):
    x, y, z = K["p"]; turn("pelvis", "loc", (x, -y, z)); [turn("pelvis", a, v) for a, v in zip("xyz", K["pr"])]; a, b, c = K["sp"]
    turn("spine_01", "x", a * .55); turn("spine_01", "y", b * .5); turn("spine_01", "z", c * .4); turn("spine_02", "x", a * .45); turn("spine_02", "y", b * .5); turn("spine_02", "z", c * .6)
    for n, q in (("neck_01", K["nk"]), ("head", K["hd"])): [turn(n, a, v) for a, v in zip("xyz", q)]
    turn("prop_backpack", "x", K["pk"][0]); turn("prop_backpack", "loc", (0, 0, K["pk"][1])); h = K["hr"][0]; turn("hair_front", "x", -h); turn("hair_back", "x", h); turn("hair_top", "loc", (0, 0, h * .0006)); turn("hair_l", "y", -h * .7); turn("hair_r", "y", h * .7)
    for s, k in (("l", 1), ("r", -1)):
        f, up, pitch, ox, yaw = K[s + "f"]; man_gait.foot(s, f, max(up, 0), pitch, ox * k, yaw * k, (.16 * k, -1, 0), toe); u, bend, out, inn, down = K[s + "a"]; man_gait.arm_swing(s, u, bend, out, inn, down); curl(s, K["cu"][k < 0], 0 if K["cu"][k < 0] < 20 else .7); turn("eye_" + s, "x", K["ey"][0]); turn("eye_" + s, "z", K["ey"][1])
    up_()


def cat(K, wag=None):
    y, z = K["b"]; pitch, arch, ext = K["bp"]; legs = {n: (K[n][0] - y, max(K[n][1], 0) + .004 * math.sin(math.radians(max(min(K[n][2], 90), 0))), K[n][2], K[n][3]) for n in ("fl", "fr", "hl", "hr")}; sc = {s: float(np.clip(-(K["f" + s][0] - y) / .15 * 19, -28, 18)) for s in "lr"}
    for n, k, v in cat_gait.build(legs, z, pitch, arch, sc, list(K["tl"]), K["nh"][0], K["nh"][1], ext, True): turn(n, k, (0, -y, z) if n == "cat_root" else v)
    a, b, c = K["sd"]; turn("cat_neck_1", "z", a); turn("cat_neck_2", "z", a * .5); turn("cat_head", "z", b); turn("cat_head", "y", c); [turn("cat_ear_" + s, "x", -K["er"][0] - (K["er"][1] if s == "l" else 0)) for s in "lr"]
    for i in range(8): turn("cat_tail_%d" % (i + 1), "z", K["tz"][0] * (.35 + .16 * i) + (wag(i) if wag else 0))


def mix(base, keys, s):
    """smooth through keyed times without running past a key; what a key leaves out is carried straight through"""
    out = {}
    for n in base:
        q = [(t, k[n]) for t, k in keys if n in k]; T = np.array([a for a, _ in q]); V = np.array([v for _, v in q], float)
        if len(q) == 1 or s <= T[0]: out[n] = tuple(V[0]); continue
        if s >= T[-1]: out[n] = tuple(V[-1]); continue
        h = np.diff(T)[:, None]; d = np.diff(V, axis=0) / h; m = np.zeros_like(V); a, b = d[:-1], d[1:]; w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
        with np.errstate(divide="ignore", invalid="ignore"): m[1:-1] = np.where(a * b > 0, (w1 + w2) / (w1 / a + w2 / b), 0)
        i = int(np.searchsorted(T, s, "right") - 1); H_ = T[i + 1] - T[i]; u = (s - T[i]) / H_; out[n] = tuple((1 + 2 * u) * (1 - u) ** 2 * V[i] + u * (1 - u) ** 2 * H_ * m[i] + u * u * (3 - 2 * u) * V[i + 1] + u * u * (u - 1) * H_ * m[i + 1])
    return out


def up_down(t, a, b, c, d): e = lambda x: (lambda q: q * q * (3 - 2 * q))(min(max(x, 0.), 1.)); return e((t - a) / (b - a)) * (1 - e((t - c) / (d - c)))


def idle(t):
    """two breaths, one slow shift of weight, one look at each other"""
    w = 2 * math.pi * t; sw = math.sin(w); br = math.sin(2 * w); bl = math.sin(2 * w - .7); look = up_down(t, .36, .46, .70, .82); her = up_down(t, .40, .48, .76, .88); K = {k: tuple(v) for k, v in MAN.items()}
    K["p"] = (.020 * sw, .004 * math.cos(w), -.016 - .003 * bl); K["pr"] = (.6 * math.cos(w), 2.0 * sw, 2.0 * math.sin(w - .5)); K["sp"] = (2.5 - 1.5 * br + 5 * look, -2.4 * sw, -1.5 * math.sin(w - .5) + 5 * look); K["nk"] = (.8 * br + 8 * look, 0, 3 + 12 * look); K["hd"] = (.5 * br + 13 * look, .8 * sw + 3 * look, 4 + 2 * math.sin(w - 1) + 25 * look); K["ey"] = (13 * look, 12 * look)
    K["la"] = (3 + 1.6 * bl - 2 * look, 18 + 2.5 * bl, .18 + .012 * bl, -.02, 7 - 1.6 * br); K["ra"] = (0 - 1.6 * bl + 3 * look, 20 + 2.5 * math.sin(2 * w - 1), .18 + .012 * bl, -.02, 7 - 1.6 * br); K["cu"] = (13 + 2 * bl, 13 - 2 * bl); K["pk"] = (-.5 * bl, .0012 * bl); man(K)
    C = {k: tuple(v) for k, v in CAT.items()}; cb = math.sin(3 * w); C["b"] = (.006 * math.sin(w + 1), -.004 + .0016 * cb); C["bp"] = (.5 * math.sin(w + 1), 2 + .8 * cb, 0); C["nh"] = (-1 + .7 * cb - 17 * her, -8 + 3 * math.sin(w + .4) - 17 * her); C["sd"] = (-7 - 11 * her + 9 * up_down(t, .06, .12, .24, .32), -10 - 14 * her + 16 * up_down(t, .06, .12, .24, .32), 6 * her)
    C["er"] = (0, 24 * (up_down(t, .150, .160, .165, .185) + up_down(t, .195, .205, .210, .235))); cat(C, lambda i: (2.0 + 1.9 * i) * math.sin(2 * w - .55 * i))


# the jump, key by key: (seconds, pose); feet stand where they stand in the idle
_l, _r = MAN["lf"], MAN["rf"]; ft = lambda q, pitch: (q[0], 0, pitch) + q[3:]
JM = [(0, MAN),
      (.085, dict(p=(0, .035, -.275), pr=(25, 0, 0), sp=(27, 0, 0), nk=(-8, 0, 1), hd=(-20, 0, 2), lf=_l, rf=_r, la=(-50, 24, .44, -.16, 9), ra=(-56, 24, .44, -.16, 9), cu=(26, 26), pk=(2, -.004), hr=(3,), ey=(0, 0))),
      (.135, dict(p=(0, .045, -.105), pr=(15, 0, 0), sp=(10, 0, 0), nk=(-5, 0, 0), hd=(-14, 0, 0), lf=ft(_l, 26), rf=ft(_r, 26), la=(-8, 44, .56, -.16, 6), ra=(18, 52, .50, -.14, 4), pk=(-1, -.012), hr=(0,))),
      (.18, dict(p=(0, .040, .072), pr=(4, 0, 0), sp=(-4, 0, 0), nk=(-4, 0, 0), hd=(-10, 0, 0), lf=ft(_l, 54), rf=ft(_r, 58), la=(4, 62, .30, .05, 2), ra=(96, 50, .26, .06, -8), cu=(34, 34), pk=(-3, -.014), hr=(-5,))),
      (.27, dict(p=(0, .02, .040), pr=(3, 0, -5), sp=(-7, 0, -6), nk=(-4, 0, 3), hd=(-12, 0, 5), lf=(.21, .37, 24, -.035, 5), rf=(-.13, .05, 74, -.05, 9), la=(-32, 58, .34, .0, 5), ra=(150, 24, .22, -.02, -20), cu=(38, 42), pk=(-3, -.010), hr=(-7,))),
      (.46, dict(p=(0, .01, .015), pr=(6, 0, -5), sp=(-2, 0, -5), nk=(-3, 0, 3), hd=(-6, 0, 4), lf=(.23, .43, 14, -.03, 5), rf=(-.21, .22, 80, -.05, 10), la=(-22, 66, .48, -.05, 2), ra=(140, 30, .34, -.05, -18), pk=(0, .002), hr=(0,))),
      (TOP, dict(p=(0, 0, .0), pr=(9, 0, -2), sp=(5, 0, -2), nk=(0, 0, 1), hd=(2, 0, 2), lf=(.19, .36, 4, -.03, 6), rf=(-.17, .27, 62, -.04, 11), la=(8, 72, .95, -.45, -4), ra=(88, 52, .95, -.45, -13), cu=(24, 24), pk=(2, .012), hr=(7,))),
      (AIR, dict(p=(0, 0, .0), pr=(7, 0, 0), sp=(7, 0, 0), nk=(4, 0, 1), hd=(9, 0, 2), lf=(.10, .10, -2, -.02, 8), rf=(-.07, .13, 28, -.03, 12), la=(12, 104, 1.75, -.95, -9), ra=(34, 104, 2.1, -.95, -14), cu=(18, 18), pk=(4, .022), hr=(13,), ey=(8, 0))),
      (ON, dict(p=(0, .01, -.030), pr=(9, 0, 0), sp=(9, 0, 0), nk=(4, 0, 1), hd=(6, 0, 2), lf=ft(_l, 12), rf=ft(_r, 16), la=(10, 82, 1.45, -.80, -5), ra=(24, 88, 1.60, -.80, -8), pk=(3, .018), hr=(12,), ey=(8, 0))),
      (ON + .075, dict(p=(0, .04, -.300), pr=(24, 0, 0), sp=(25, 0, 0), nk=(-2, 0, 1), hd=(-8, 0, 2), lf=_l, rf=_r, la=(-4, 50, .85, -.35, 7), ra=(-8, 54, .80, -.30, 7), cu=(24, 24), pk=(-2, -.012), hr=(-6,), ey=(0, 0))),
      (ON + .15, dict(p=(0, .04, -.275), pr=(23, 0, 0), sp=(22, 0, 0), nk=(-4, 0, 1), hd=(-12, 0, 2), lf=_l, rf=_r, la=(-22, 38, .46, -.08, 9), ra=(-26, 38, .44, -.08, 9), pk=(1, .004), hr=(3,))),
      (ON + .33, dict(p=(0, .005, -.035), pr=(4, 0, 0), sp=(4, 0, 0), nk=(-1, 0, 3), hd=(-3, 0, 4), la=(9, 24, .20, -.02, 6), ra=(6, 26, .20, -.02, 6), cu=(14, 14), pk=(-1, -.003), hr=(-1,))),
      (END, MAN)]
_d = lambda q: (0, 0, q, 0); STREAM = (-12, -20, -24, -22, -14, -4, 4, 10)
JC = [(0, CAT),
      (.085, dict(b=(-.012, -.086), bp=(-4, 18, -.006), fl=(.004, .012, 16, 20), fr=(0, .003, 8, 10), hl=_d(6), hr=_d(6), nh=(8, -22), tl=(-14, -22, -14, 2, 14, 14, 4, -10), sd=(-2, -3, 0), er=(10, 0))),
      (.135, dict(b=(.026, -.030), bp=(-21, 6, .006), fl=(.075, .120, 36, 50), fr=(.050, .095, 38, 54), hl=(0, 0, 24, 0), hr=(0, 0, 24, 0), nh=(4, -14), tl=(-26, -34, -30, -16, 0, 10, 10, 4))),
      (.18, dict(b=(.030, -.006), bp=(-33, -4, .012), fl=(.165, .265, 14, 26), fr=(.125, .235, 20, 32), hl=(0, 0, 62, 6), hr=(0, 0, 58, 6), nh=(0, -6), tl=(-34, -46, -46, -36, -20, -6, 4, 8), sd=(0, 0, 0), er=(18, 0))),
      (.27, dict(b=(.040, .062), bp=(-28, -13, .028), fl=(.235, .300, -22, -10), fr=(.195, .270, -20, -8), hl=(-.165, .105, 96, 88), hr=(-.135, .085, 92, 84), nh=(4, -6), tl=STREAM)),
      (.46, dict(b=(.015, .060), bp=(-12, -6, .020), fl=(.205, .205, -26, -14), fr=(.150, .175, -16, -4), hl=(-.170, .150, 90, 92), hr=(-.120, .165, 84, 88), nh=(8, -4), tl=(6, 6, 6, 8, 12, 18, 26, 34), er=(8, 0))),
      (TOP, dict(b=(0, .045), bp=(5, 12, 0), fl=(.125, .125, -14, -2), fr=(.075, .110, 4, 14), hl=(-.060, .155, 58, 72), hr=(-.015, .150, 48, 62), nh=(8, -2), tl=(34, 42, 48, 54, 58, 62, 64, 66), er=(0, 0))),
      (AIR, dict(b=(0, .010), bp=(17, 8, .004), fl=(.070, .030, -18, -10), fr=(.045, .040, -12, -6), hl=(-.075, .120, 52, 66), hr=(-.040, .105, 44, 58), nh=(-6, 0), tl=(52, 68, 80, 88, 92, 94, 94, 92), sd=(0, 0, 0), er=(12, 0))),
      (ON, dict(b=(-.010, -.022), bp=(13, 10, 0), fl=(0, 0, -6, 0), fr=(0, 0, -4, 0), hl=(-.02, .055, 34, 44), hr=(-.01, .050, 30, 40), nh=(-4, -6), tl=(50, 70, 84, 92, 96, 96, 92, 88))),
      (ON + .05, dict(b=(-.012, -.060), bp=(6, 16, -.004), fl=_d(0), fr=_d(0), hl=_d(8), hr=_d(8), nh=(4, -14), tl=(38, 60, 78, 90, 98, 100, 98, 94))),
      (ON + .12, dict(b=(-.008, -.078), bp=(-1, 17, -.006), hl=_d(3), hr=_d(3), nh=(7, -20), tl=(14, 24, 38, 54, 70, 84, 92, 94), er=(6, 0))),
      (ON + .30, dict(b=(0, -.014), bp=(0, 4, 0), hl=_d(0), hr=_d(0), nh=(1, -9), tl=(2, 0, 10, 26, 44, 58, 68, 72), sd=(-4, -6, 0), er=(0, 0))),
      (END, CAT)]


def jump(s): a = min(max(s / .06, 0), 1) * min(max((END - s) / .10, 0), 1); q = min(max((s - OFF) / .11, 0), 1); man(mix(MAN, JM, s), 1 - q * q * (3 - 2 * q) if OFF < s < TOP else None); cat(mix(CAT, JC, s))      # the toes uncurl over a tenth of a second after take-off


def fall(t):
    """hanging in the air until the ground comes: arms and tail work for balance"""
    w = 2 * math.pi * t; K = mix(MAN, JM, AIR); C = mix(CAT, JC, AIR); s, c = math.sin(w), math.cos(w); v = lambda q, *d: tuple(a + b for a, b in zip(q, d)) + tuple(q[len(d):])
    K["la"] = v(K["la"], 6 * s, 5 * c, .05 * c); K["ra"] = v(K["ra"], -6 * s, 5 * s, -.05 * c); K["lf"] = v(K["lf"], .02 * s, .012 * c, 4 * s); K["rf"] = v(K["rf"], -.02 * s, -.012 * c, -4 * s); K["sp"] = v(K["sp"], 1.2 * c, 1.5 * s); K["hr"] = (13 + 3 * s,); K["pk"] = v(K["pk"], 1.5 * s, .003 * s); man(K)
    C["hl"] = v(C["hl"], .012 * s, .008 * c); C["hr"] = v(C["hr"], -.012 * s, -.008 * c); C["fl"] = v(C["fl"], .008 * c); C["fr"] = v(C["fr"], -.008 * c); cat(C, lambda i: (1.0 + 1.2 * i) * math.sin(w - .6 * i))


def pose(name): g, t = name.split(":"); dict(idle=idle, jump=jump, fall=fall)[g](float(t))

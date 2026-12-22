"""Hand-written dance moves for Jeff and Patrick (user, 2026-12-22: "Rebuild those three", then "rebuild those the same way"): see NAMES.
Called by both fluid.py scripts: pose(name, who, ...) -> times, local rotations, local positions (30 frames a second). One beat = 0.42 s.
Everything is said in the dancer's own axes: x = his left, y = up, z = toward the crowd; lengths in Jeff metres (S scales Patrick).
An arm key is (way of the upper arm, way of the forearm); IK pulls the wrist onto a point where a hand rests on something.
  vogue        56 frames, the strike at 0.672 s: frame the face left, right, STRIKE, sweep, low lunge, hand to the hat
  disco_point  51 frames, a loop of four beats: point up right, down across, point up left, roll the hands low
  duo_hipbump  65 frames, bumps at .60 1.02 1.44: two small ones with the fists pumping, a wind-up, one big one with the arms thrown up
  run_man      loop, a knee drive on every "and", the standing foot pulled back TRAVEL a beat (boss.gd turns him along his path)
  grapevine_r  loop, side, behind, side, across in front with a clap; the feet stay put on the floor at TRAVEL a beat to his left; grapevine_l = mirror
  blow_kiss    49 frames, the kiss leaves at 0.80 s"""
import os
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.interpolate import PchipInterpolator
A = np.array; B = .42; X, Y, Z = np.eye(3); rad = np.radians
NAMES = {"J": ("dance", "vogue", "disco_point", "duo_hipbump", "run_man", "floss", "grapevine_l", "grapevine_r", "blow_kiss"), "P": ("dance", "disco_point", "duo_hipbump", "run_man", "floss", "grapevine_l", "grapevine_r")}
HITS = (.60, 1.02, 1.44)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def ss(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def frame(d, p): d = unit(d); p = unit(p - (p * d).sum(-1, keepdims=True) * d); return np.stack([d, p, np.cross(d, p)], -1)


# ---- how a trained dancer times it (research 2026-12-22, docs/research/pro_dance.md): the weight goes first, then ribs, upper arm, forearm, wrist, fingers;
# a hit arrives fast and a touch early, runs a little past itself, settles, and then the hold keeps breathing; soft passages run through without stopping.
CH = ("hip", "hrot", "torso", "head", "armL", "armR", "handL", "handR", "gripL", "gripR", "footL", "footR")
OVER = dict(hip=.10, hrot=.12, torso=.14, head=.12, armL=.07, armR=.07, handL=.20, handR=.20)                       # how far past the pose a hit runs
ANT = dict(hip=.10, hrot=.12, torso=.12, head=.06, armL=.06, armR=.06)                                              # and how far back it winds up
BREATH = dict(hip=(0, -.014, 0), torso=(-2.2, 0, 0), head=(-1.8, 0, 0), handL=(0, .06, 0, 0, 0, 0), handR=(0, .06, 0, 0, 0, 0))
LAG = dict(hip=-.050, hrot=-.045, foot=-.045, torso=.0, head=-.025, arm=.0, fore=.022, hand=.050, grip=.070)         # s, + = later


def phrase(T, steps, clock, loop=None, lag={}):
    """steps = [(beat, kind, travel in beats, {channel: value})]; kind "hit" = arrive sharply, "via" = pass through, "soft" = ease in and rest. A channel left out
    keeps its last pose. -> {channel: function of a time shift in s}"""
    keys = {c: [] for c in CH}; last = {}; n = len(steps); lagged = dict(LAG, **lag)
    seq = [(k, b, kd, go, d) for k, (b, kd, go, d) in enumerate(steps)]
    if loop: seq = [(k, b + loop * r, kd, go, d) for r in (-2, -1, 0, 1, 2) for k, b, kd, go, d in seq]
    for k, b, kd, go, d in seq:
        for c in CH:
            if c not in d: continue
            v = np.asarray(d[c], float); q = keys[c]
            if c not in last: q.append((b, v)); last[c] = v; continue
            pv = last[c]; df = v - pv; st = b - go; br = np.asarray(BREATH.get(c, 0.)); foot = c.startswith(("foot", "grip")); e = q[-1][0]
            if kd == "via" and b - e > .8 and last.get(c + "k") != "via": q.append((b - .5, pv + (0 if foot else br))); e = b - .5
            if kd != "via" and st > e + .04 and last.get(c + "k") != "via": q.append((st, pv + (0 if foot else br - ANT.get(c, 0.) * df * (kd == "hit"))))      # held till here, breathing, then a small wind-up
            if kd == "hit" and not foot: o = OVER.get(c, 0.); q += [(b, v + o * df), (b + .20, v - .22 * o * df), (b + .42, v)]
            else: q.append((b, v))
            last[c] = v; last[c + "k"] = kd
    f = {}
    for c in CH:
        if not keys[c]: continue                                                                            # walking feet come from feet()
        ks = {}
        for b, v in sorted(keys[c], key=lambda x: x[0]): ks[round(b, 4)] = v
        kb = A(sorted(ks)); keep = [0]
        for m in range(1, len(kb)):
            if kb[m] - kb[keep[-1]] > .03: keep.append(m)
        kb = kb[keep]; f[c] = (lambda pc, a, z: lambda sh: pc(np.clip(clock(sh), a, z)))(PchipInterpolator(kb, A([ks[x] for x in kb]), axis=0), kb[0], kb[-1])
    return f, lagged


m_ = lambda v: tuple(A(v, float) * A([-1, 1, 1] * (len(v) // 3)))                                                   # the same thing on the other side
def flip(d):
    """mirror a pose"""
    o = {}
    for c, v in d.items():
        v = tuple(v); n = c if c[-1] not in "LR" else c[:-1] + "RL"["LR".index(c[-1])]
        o[n] = m_(v) if c == "hip" or c[:3] in ("arm", "han") else (v[0], -v[1], -v[2]) if c in ("hrot", "torso", "head") else (-v[0], v[1], v[2], -v[3], v[4]) if c.startswith("foot") else v
    return o
DOWN = lambda sx: (sx * .36, -.92, .02, sx * .16, -.90, .42); FWD = lambda sx: (sx * .05, -1., .25, -sx, 0, 0)       # arm: way of the upper arm, of the forearm. hand: way of the fingers, way the palm faces
HIP = lambda sx: (sx * .74, -.64, -.20, -sx * .60, -.70, .38); HH = lambda sx: (-sx * .10, -.50, .86, -sx, -.1, 0)
FLAT = (.10, .16)


BRIM = eval(os.environ.get("BRIM", "(-.175, .375, .09)"))                                                                # edge of the hat over his right temple, from the head joint


def vogue(who):
    S = 1.; T = 56; t = np.arange(T) / 30.; F = lambda x, z, l=0, y=0, h=0: (x, z, l, y, h)
    #  hrot, torso, head: pitch (+ = forward), yaw (+ = to his left), roll (+ = left side up)
    start = dict(hip=(0, -.02, 0), hrot=(0, 0, 0), torso=(2, 0, 0), head=(0, 0, 0), armL=DOWN(1), armR=DOWN(-1), handL=FWD(1), handR=FWD(-1), gripL=FLAT, gripR=FLAT, footL=F(.12, 0, 0, 12), footR=F(-.12, 0, 0, -12))
    f1 = dict(hip=(.10, -.048, .01), hrot=(0, -10, 13), torso=(-2, 12, -15), head=(-3, -14, -13), armR=(-.66, -.30, .69, .93, .20, .30), handR=(1, .06, .16, 0, -1, .12), armL=(.70, -.10, .66, -.16, .97, .10), handL=(-.02, 1, .02, -1, 0, .1), footL=F(.13, 0, 0, 16), footR=F(-.20, .10, 0, -26, 36), gripL=(.03, .06), gripR=(.03, .06))
    f2 = flip(f1); f2["head"] = (-5, 18, 14)
    gather = dict(hip=(-.015, -.135, -.03), hrot=(12, 0, -3), torso=(24, 0, 0), head=(17, 0, 0), armR=(-.42, -.72, .55, .60, .42, .68), armL=(.42, -.72, .55, -.60, .42, .68), handR=(.5, .75, .4, .3, 0, -1), handL=(-.5, .75, .4, -.3, 0, -1), gripL=(.45, .55), gripR=(.45, .55), footL=F(.13, 0, 0, 14), footR=F(-.15, .03, 0, -18))
    strike = dict(hip=(.115, -.070, .02), hrot=(-5, -14, 17), torso=(-13, 16, -20), head=(-12, -30, 4), armR=(-.44, .88, .16, -.38, .92, .10), handR=(-.92, .38, .1, .1, .1, 1), armL=(.58, -.78, .14, .66, -.73, .16), handL=(.95, .20, .2, -.1, -.9, .3), gripL=(-.08, .02), gripR=(-.08, .02), footL=F(.12, 0, 0, 18), footR=F(-.335, .10, 0, -38, 46))
    wrist = dict(footR=F(-.335, .10, 0, -38, 44), handR=(.35, .90, .25, .9, -.2, -.3), handL=(-.2, -.55, .8, -.9, .2, .3), gripL=(.30, .42), gripR=(.30, .42), torso=(-9, 12, -17), head=(-8, -20, 2), hip=(.095, -.072, .01))
    over = dict(hip=(-.04, -.085, .01), hrot=(4, 8, -2), torso=(4, 10, -4), head=(-2, -6, 0), armR=(.10, .86, .50, .46, .82, .34), handR=(.7, .65, .3, .2, -.3, .9), armL=(.55, -.30, .78, .20, .30, .93), handL=(.1, .3, .95, -.4, .8, 0), gripL=(.15, .25), gripR=(.15, .25), footL=F(.28, 0, .03, 30, 26), footR=F(-.33, .06, 0, -46, 4))
    lunge = dict(hip=(-.20, -.235, .03), hrot=(6, 24, -7), torso=(-2, -16, 17), head=(-2, 30, -6), armL=(.90, -.02, .42, .95, .08, .30), handL=(.86, .48, .15, .1, -.4, .9), armR=(-.80, -.18, .57, .30, .10, .95), handR=(.5, .5, .7, .6, -.6, .3), gripL=(.0, .08), gripR=(.2, .3), footL=F(.46, -.03, 0, 40, 30), footR=F(-.31, .06, 0, -50))
    brim = dict(hip=(-.205, -.25, .03), torso=(-4, -20, 20), head=(9, 20, -10), armR=(-.80, .30, .52, .30, .93, .20), handR=(.42, .84, .12, .5, -.4, -.5), gripR=(.18, .45), armL=(.92, -.10, .36, .97, -.04, .24), handL=(.90, .40, .15, .1, -.5, .85))
    look = dict(head=(-7, 24, -12), torso=(-6, -20, 21), hip=(-.205, -.242, .03))
    rise = dict(hip=(-.06, -.10, .0), hrot=(4, 8, -3), torso=(4, -4, 4), head=(-2, 10, -3), armR=(-.62, -.30, .72, .05, .10, .99), armL=(.66, -.68, .30, .30, -.60, .74), handL=(.2, -.7, .7, -1, 0, 0), handR=(-.1, -.2, 1, 1, 0, 0), gripL=FLAT, gripR=FLAT, footL=F(.18, 0, .035, 18, 14), footR=F(-.27, .03, 0, -34, 6))
    end = dict(start, footR=F(-.12, 0, 0, -12))
    st = [(-1.6, "soft", 0, start), (-1.0, "hit", .50, f1), (-.46, "hit", .34, f2), (-.25, "via", 0, gather), (0, "hit", .30, strike), (.62, "soft", .34, wrist), (.98, "via", 0, over), (1.40, "soft", .3, lunge), (1.86, "hit", .46, brim), (2.12, "soft", .2, look), (2.50, "via", 0, rise), (2.75, "soft", .2, end)]
    f, lag = phrase(T, st, lambda sh: (t - sh - .672) / B); b = (t - .672) / B; on = ss(1.42, 1.84, b) * ss(2.42, 2.16, b)                                              # two fingers and the thumb take the brim: wrist = the brim's edge, less the hand
    return dict(S=S, t=t, f=f, lag=lag, knee=(.34, .34), ik={"L": [], "R": [(on, ("head", BRIM, -.150))]})


def disco(who):
    S = 1. if who == "J" else .86; T = 51; t = np.arange(T) / 30.; F = lambda x, z, l=0, y=0, h=0: (x, z, l, y, h); clock = lambda sh: (t - sh) / t[-1] * 4.
    up = dict(hip=(.115, -.070, .01), hrot=(-4, -10, 17), torso=(-11, -18, -21), head=(-15, -34, 4), armR=(-.60, .77, .22, -.66, .73, .18), handR=(-.67, .72, .18, .3, .2, .9), armL=HIP(1), handL=HH(1), gripR=(0, .95), gripL=(.15, .2), footL=F(.13, 0, 0, 18), footR=F(-.33, .08, 0, -34, 46))
    dip = dict(hip=(-.01, -.135, -.01), hrot=(8, 4, 0), torso=(12, 8, 0), head=(4, -8, 0), armR=(-.66, -.22, .72, -.10, -.35, .93), handR=(-.1, -.5, .86, .9, -.3, 0), footL=F(.14, .01, 0, 16), footR=F(-.20, .04, .03, -22, 12))
    down = dict(hip=(-.115, -.045, -.02), hrot=(9, 18, -14), torso=(20, 40, -10), head=(13, 34, 2), armR=(.44, -.66, .60, .84, -.48, .24), handR=(.85, -.50, .15, -.2, -.5, -.8), footL=F(.22, .08, 0, 34, 42), footR=F(-.14, .01, 0, -16))
    swap = dict(hip=(-.02, -.14, -.01), hrot=(7, 2, 0), torso=(9, 6, 0), head=(2, 12, 0), armR=(-.42, -.88, .22, .20, -.75, .62), handR=(.1, -.6, .8, .9, 0, 0), gripR=(.4, .5), armL=(.50, -.62, .60, -.10, .52, .85), handL=(-.1, .6, .8, -.9, 0, -.1), gripL=(0, .95), footL=F(.22, .05, .03, 26, 14), footR=F(-.14, .01, 0, -16))
    upL = flip(up)
    ro = lambda sx: (sx * .56, -.76, .33, -sx * .74, .10, .66); hr = lambda sx: (-sx, .05, .1, 0, -.2, -1)
    fold = dict(hip=(-.01, -.13, -.02), hrot=(12, 0, 0), torso=(14, 0, 0), head=(0, 0, 0), armL=ro(1), armR=ro(-1), handL=hr(1), handR=hr(-1), gripL=(.8, .85), gripR=(.8, .85), footL=F(.18, .02, 0, 18), footR=F(-.18, .02, 0, -18))
    r1 = dict(hip=(.075, -.155, -.03), hrot=(14, 0, 12), torso=(16, -6, -15), head=(-2, 4, -10)); r2 = flip(r1); r2["hip"] = (-.075, -.175, -.03); r3 = dict(r1, hip=(.06, -.135, -.02))
    e = -.05; st = [(e, "hit", .36, up), (.52, "via", 0, dip), (1 + e, "hit", .34, down), (1.54, "via", 0, swap), (2 + e, "hit", .36, upL), (2.50, "via", 0, fold), (2.75, "via", 0, r1), (3.05, "via", 0, r2), (3.34, "via", 0, r3),
        (3.62, "via", 0, dict(hip=(-.05, -.115, -.01), hrot=(6, 6, -5), torso=(6, 8, 4), head=(-2, -14, 0), armR=(-.52, -.62, .58, .05, .45, .89), handR=(0, .5, .86, .9, 0, 0), gripR=(.2, .95), armL=(.60, -.76, .10, -.35, -.62, .60), handL=HH(1), gripL=(.3, .4), footL=F(.14, .01, 0, 17), footR=F(-.24, .05, .03, -28, 20)))]
    f, lag = phrase(T, st, clock, loop=4.)
    b = clock(.022); per = lambda x, lo, hi, w: sum(ss(lo - w, lo, x + 4 * r) * ss(hi + w, hi, x + 4 * r) for r in (-1, 0, 1)); roll = per(b, 2.62, 3.36, .20); a = 2 * np.pi * (b - 2.5) * 2.2                     # two turns of the forearms
    def ik(sx, ph, lo, hi): return [(per(b, lo, hi, .30), ("hips", tuple(A([sx * (.215 if who == "J" else .235), .11, -.045])))), (roll, ("chest", np.stack([sx * .075 + 0 * b, .03 + .085 * np.sin(a + ph), .33 + .085 * np.cos(a + ph)], 1)))]
    return dict(S=S, t=t, f=f, lag=lag, knee=(.36, .36), ik={"R": ik(-1, 0, 1.92, 2.22), "L": ik(1, np.pi, -.10, 1.22)})


D = dict(zip(("J", "P"), eval(os.environ.get("BUMP", "((.19,.20,.20),(.19,.20,.20))"))))                             # how far each one's hips travel to meet the other's, metres of their own


def bump(who):
    """written for the one on the left of the stage (Jeff, partner on his left); Patrick is the mirror image. Weight on the outer leg, the near hip driven in and up."""
    S = 1. if who == "J" else .86; T = 65; t = np.arange(T) / 30.; F = lambda x, z, l=0, y=0, h=0: (x, z, l, y, h); h1, h2, h3 = HITS; d1, d2, d3 = D[who]; lo = -.125 if who == "J" else -.015; x = .16 if who == "J" else .15           # Jeff sinks to Patrick's hip
    far = lambda h=0: F(-x, 0, 0, -20, h); near = lambda h=0, l=0: F(x, .03, l, 16, h); fs = lambda sx: (-sx * .15, .55, .82, -sx, 0, 0); fist = (1., 1.)
    start = dict(hip=(0, -.02, 0), hrot=(0, 0, 0), torso=(2, 0, 0), head=(0, 0, 0), armL=DOWN(1), armR=DOWN(-1), handL=FWD(1), handR=FWD(-1), gripL=FLAT, gripR=FLAT, footL=near(), footR=far())
    start.update(dict(armL=(.60, -.35, -.68, .12, -.96, .22), armR=(-.63, -.69, .35, .50, -.82, .30)) if who == "J" else dict(armL=(.30, -.85, .35, -.25, -.45, .85), armR=(-.40, .55, .60, .08, .85, .40), handR=(.1, .9, .4, 1, 0, 0)))      # where duo_groove leaves their arms
    #  both arms swing together, opposite to the hips: toward him on the wind-up, to the outside on the bump
    toP = lambda y: dict(armL=(.34, -.90 + y, .26, -.10, .35, .93), armR=(-.10, -.86 + y, .50, .50, .30, .81), handL=fs(1), handR=fs(-1), gripL=fist, gripR=fist)
    out = lambda y: dict(armL=(.02, -.80 + y, .60, -.62, .38, .68), armR=(-.62, -.66 + y, .42, -.22, .62, .75), handL=fs(1), handR=fs(-1), gripL=fist, gripR=fist)
    w1 = dict(hip=(-.10, lo - .045, 0), hrot=(6, -10, -11), torso=(9, 12, -5), head=(2, 38, -3), footL=near(22), footR=far(), **toP(0)); b1 = dict(hip=(d1, lo + .0, .01), hrot=(-1, 10, 17), torso=(1, -10, 24), head=(-3, 6, -8), footL=near(26), footR=far(), **out(0))
    w2 = dict(hip=(-.105, lo - .06, 0), hrot=(8, -12, -12), torso=(12, 14, -4), head=(4, 36, -3), footL=near(24), footR=far(), **toP(.05)); b2 = dict(hip=(d2, lo + .0, .01), hrot=(-2, 12, 19), torso=(0, -12, 27), head=(-5, 4, -9), footL=near(30), footR=far(), **out(.14))
    w3 = dict(hip=(-.15, lo - .125, -.03), hrot=(15, -18, -14), torso=(27, 20, -2), head=(12, 38, 0), footL=near(32), footR=far(), armL=(.26, -.95, -.10, .02, -.80, .60), armR=(-.34, -.92, .05, .20, -.78, .60), handL=fs(1), handR=fs(-1), gripL=fist, gripR=fist)
    thr = dict(armL=(.16, -.10, .98, -.05, .80, .60), armR=(-.40, -.05, .92, -.10, .80, .58))
    b3 = dict(hip=(d3, lo + .005, .02), hrot=(-6, 16, 22), torso=(-11, -14, 35), head=(-15, 0, -12), footL=near(40), footR=far(), armL=(.0, .97, .22, -.22, .97, .10), armR=(-.66, .74, .12, -.50, .86, .06), handL=(-.05, .98, .15, .1, 0, 1), handR=(-.72, .68, .1, .2, .1, 1), gripL=(-.12, -.10), gripR=(-.12, -.10))
    rec = dict(hip=(-.085, lo * .5 - .03, 0), hrot=(3, -8, -8), torso=(-3, -4, 8), head=(-9, 10, 2), footL=near(10)); fall = dict(armL=(.30, -.35, .89, -.10, .30, .95), armR=(-.52, -.30, .80, .05, .30, .95), handL=(-.1, .3, .95, -1, 0, 0), handR=(.1, .3, .95, 1, 0, 0), gripL=FLAT, gripR=FLAT)
    g = lambda d, k: {a: v for a, v in d.items() if (a in ("hip", "hrot", "footL", "footR")) == k}                      # the hips are placed to the frame: they meet, stay two frames, and spring back
    f, lag = phrase(T, [(0, "soft", 0, start), (.17, "via", 0, dict(armL=(.34, -.93, -.04, .02, -.97, .22)) if who == "J" else {}), (h1 - .20, "soft", .23, g(w1, 0)), (h1, "hit", .13, g(b1, 0)), (h2 - .16, "soft", .16, g(w2, 0)), (h2, "hit", .13, g(b2, 0)), (h3 - .19, "soft", .16, g(w3, 0)), (h3 - .10, "via", 0, thr), (h3 - .015, "hit", .085, g(b3, 0)), (h3 + .34, "soft", .2, g(rec, 0)), (h3 + .46, "via", 0, fall), (2.134, "soft", .2, dict(start, armL=(.30, -.92, .0, -.18, -.80, .55)))], lambda sh: t - sh, lag=dict(hip=0, hrot=0, foot=0, torso=.0, head=.045, fore=.018, hand=.040, grip=.055))
    hk = [(0, start), (h1 - .20, w1), (h1 - .13, w1), (h1, b1), (h1 + .034, b1), (h2 - .17, w2), (h2 - .13, w2), (h2, b2), (h2 + .034, b2), (h3 - .18, w3), (h3 - .13, w3), (h3, b3), (h3 + .05, b3), (h3 + .27, rec), (2.134, start)]
    for c in ("hip", "hrot", "footL", "footR"):
        kv = [(k, d[c]) for k, d in hk if c in d]; f[c] = (lambda pc: lambda sh: pc(np.clip(t - sh, 0, 2.134)))(PchipInterpolator(A([k for k, _ in kv]), A([v for _, v in kv], float), axis=0))
    if who == "P":
        o = dict(f); mir = {"hip": A([-1, 1, 1]), "hrot": A([1, -1, -1]), "torso": A([1, -1, -1]), "head": A([1, -1, -1]), "arm": A([-1, 1, 1, -1, 1, 1]), "hand": A([-1, 1, 1, -1, 1, 1]), "grip": A([1, 1]), "foot": A([-1, 1, 1, -1, 1])}
        for c in CH: s_ = c if c[-1] not in "LR" else c[:-1] + "RL"["LR".index(c[-1])]; f[c] = (lambda g_, k: lambda sh: g_(sh + (.0 if c0(k) else .02)) * mir[k.rstrip("LR")])(o[s_], c)      # his arms and head a hair behind Jeff's, as two people are
    w = np.maximum(1 - ss(.0, .42, t), ss(1.72, 2.13, t)); ro = {"J": (-176, 79), "P": (83, 86)}[who]                   # duo_groove holds the upper arms rolled this far from mine
    return dict(S=S, t=t, f=f, lag=lag, knee=(.32, .32), ik={"L": [], "R": []}, roll={"L": ro[0] * w, "R": ro[1] * w})
c0 = lambda k: k in ("hip", "hrot", "footL", "footR")


TRAVEL = .40                                                                                                         # metres a beat they cover in the show (Jeff metres)
def feet(contacts, clock, v, up, heel):
    """a walking foot: contacts = [(lands, leaves, x, z, turn)] on a 4-beat loop; on the floor it moves with v = (x, z) a beat, between contacts it swings `up` high"""
    def f(sh):
        b = clock(sh); o = np.zeros((len(b), 5)); n = len(contacts)
        for r in (-1, 0, 1):
            for k, (b0, b1, x, z, tn) in enumerate(contacts):
                b0, b1 = b0 + 4 * r, b1 + 4 * r; m = (b >= b0) & (b < b1); q = b[m] - b0; o[m] = np.stack([x + v[0] * q, z + v[1] * q, 0 * q, 0 * q + tn, heel * ss(.55 * (b1 - b0), b1 - b0, q)], 1)
                c0, _, x2, z2, t2 = contacts[(k + 1) % n]; c0 = c0 + 4 * r + (4 if k + 1 == n else 0); m = (b >= b1) & (b < c0); g = (b[m] - b1) / (c0 - b1); e = ss(0, 1, g); L_ = b1 - b0; xa, za = x + v[0] * L_, z + v[1] * L_
                h = np.sin(np.pi * g ** .85); o[m] = np.stack([xa + (x2 - xa) * e, za + (z2 - za) * e, up * h, tn + (t2 - tn) * e, heel * (1 - ss(.35, 1, g))], 1)
        return o
    return f
def looped(): t = np.arange(51) / 30.; return t, (lambda sh: ((t - sh) / t[-1] * 4.))
FI = lambda sx: (-sx * .10, .55, .83, -sx, 0, 0); FST = (.95, 1.)


def run_man(who):
    """v59 "Lock Strut" (replaces the arm-pumping running man): travels forward 0.40 m a beat on a smooth heel-toe glide,
    with sharp locking shapes that hit on the beats and hold while the body pops: beat 1 R arm locks up-right / L low,
    beat 2 the shape sharpens as the weight switches, beat 3 the deepest plie with R hand across the brow and L blade low,
    beat 4 pops up into a double forward point, arms fold to the ribs on the and."""
    S = 1. if who == "J" else .86; t, clock = looped(); wr = lambda sh: np.mod(clock(sh), 4.)
    e = -.05; z = .16 / S if who == "J" else .24 / S; xs = .10 / S; v = (0, -TRAVEL / S); stn = 1.45 if who == "J" else 1.10
    hR0 = (-.30, .86, .44, 0, -.22, .98); gR0 = (.05, .12)
    hl0 = (.84, -.30, .45, 0, -.95, .30); gl0 = (.08, .16)
    p0 = dict(hip=(.030, -.060, .012), hrot=(0, 5, -2), torso=(-2, 5, -3), head=(-4, -6, 0),
              armR=(-.55, .55, .63, -.35, .80, .48), handR=hR0, gripR=gR0,
              armL=(.80, -.35, .49, .82, -.32, .48), handL=hl0, gripL=gl0,
              footL=(.11, .10, 0, 10, 0), footR=(-.09, .02, 0, -8, 22))
    p0v = dict(hip=(.018, -.100, .006), hrot=(3, 3, -1), torso=(4, 3, -1), head=(-1, -4, 0),
               armR=(-.58, .48, .66, -.30, .82, .48), handR=hR0, gripR=gR0,
               armL=(.82, -.38, .42, .84, -.34, .40), handL=hl0, gripL=gl0,
               footL=(.11, .10, 0, 10, 0), footR=(-.09, .02, 0, -8, 10))
    p1 = dict(hip=(-.035, -.065, .012), hrot=(-1, -3, 1), torso=(-3, -5, 2), head=(-3, -2, 0),
              armR=(-.58, .62, .53, -.38, .86, .34), handR=(-.34, .89, .30, 0, -.15, .99), gripR=gR0,
              armL=(.84, -.30, .44, .86, -.26, .38), handL=hl0, gripL=gl0,
              footL=(.10, .02, 0, 8, 18), footR=(-.10, .10, 0, -10, 0))
    p1v = dict(hip=(-.012, -.100, .008), hrot=(4, -1, 0), torso=(5, -2, 0), head=(0, 0, 0),
               armR=(-.68, .42, .60, .25, .52, .82), handR=(.26, .55, .79, 0, -.35, .94), gripR=gR0,
               armL=(.85, -.38, .28, .88, -.34, .24), handL=hl0, gripL=gl0,
               footL=(.10, .02, 0, 8, 4), footR=(-.10, .10, 0, -10, 0))
    p2 = dict(hip=(.035, -.115, .015), hrot=(6, 2, 0), torso=(8, 3, 0), head=(8, -3, 0),
              armR=(-.85, .30, .42, .75, .20, .45), handR=(.80, .16, .40, 0, -.98, -.18), gripR=(.08, .15),
              armL=(.85, -.50, .15, .88, -.42, .12), handL=(.86, -.48, .14, 0, -.90, .42), gripL=(.05, .10),
              footL=(.11, .10, 0, 10, 0), footR=(-.09, .02, 0, -8, 26))
    p2v = dict(hip=(.028, -.098, .012), hrot=(4, 1, 0), torso=(5, 1, 0), head=(3, -1, 0),
               armR=(-.62, .34, .70, .05, .42, .90), handR=(.04, .44, .90, 0, 0, 1), gripR=gR0,
               armL=(.78, -.22, .58, .60, .05, .80), handL=(.62, .08, .78, 0, -.2, .97), gripL=gl0,
               footL=(.11, .10, 0, 10, 0), footR=(-.09, .02, 0, -8, 12))
    p3 = dict(hip=(-.020, -.035, .015), hrot=(-4, 0, 1), torso=(-6, -1, 2), head=(-3, 0, 0),
              armR=(-.50, .30, .81, -.50, .30, .81), handR=(-.48, .28, .83, 0, 0, 1), gripR=(.05, .10),
              armL=(.50, .30, .81, .50, .30, .81), handL=(.48, .28, .83, 0, 0, 1), gripL=(.05, .10),
              footL=(.10, .02, 0, 8, 16), footR=(-.10, .10, 0, -10, 0))
    p3v = dict(hip=(-.008, -.085, .010), hrot=(4, 0, 0), torso=(5, 0, 0), head=(0, 0, 0),
               armR=(-.55, -.72, -.42, .55, -.15, .82), handR=(.55, -.15, .82, 0, -.5, -.86), gripR=(.2, .3),
               armL=(.55, -.72, -.42, -.55, -.15, .82), handL=(-.55, -.15, .82, 0, -.5, -.86), gripL=(.2, .3),
               footL=(.10, .02, 0, 8, 22), footR=(-.10, .10, 0, -10, 0))
    st = [(e, "hit", .28, p0), (.50, "via", 0, p0v), (1 + e, "hit", .28, p1), (1.50, "via", 0, p1v),
          (2 + e, "hit", .26, p2), (2.50, "via", 0, p2v), (3 + e, "hit", .28, p3), (3.50, "via", 0, p3v)]
    f, lag = phrase(51, st, clock, loop=4.); f["footL"] = feet([(0, stn, xs, z, 8), (2, 2 + stn, xs, z, 8)], wr, v, .065, 26)
    f["footR"] = feet([(1, 1 + stn, -xs, z, -8), (3, 3 + stn, -xs, z, -8)], wr, v, .065, 26)
    return dict(S=S, t=t, f=f, lag=dict(lag, foot=0), knee=(.22, .22), ik={"L": [], "R": []})


def floss(who):
    """v59 "The Frame-Off" (replaces the floss arm swings, research docs/research/pro_dance.md): 4-beat in-place loop,
    held geometric frames with body pops. Outer arm locks high (beat 1), the body pops under it as the weight switches
    (beat 2), both hands frame the face (beat 3), outer arm cuts low while the inner arm stays crossed at the waist
    (beat 4). Jeff is the left dancer (outer = R); Patrick is the mirror image."""
    S = 1. if who == "J" else .86; t, clock = looped()
    F = lambda x, z, l=0, y=0, h=0: (x, z, l, y, h)
    fi = F(.10, .02, 0, 10, 0); fo = F(-.30, .02, 0, -34, 0); to = F(-.32, .02, 0, -42, 34); ti = F(.10, .02, 0, 10, 30)
    hiR = dict(armR=(-.78, .58, .18, -.35, .92, .18), handR=(-.28, .94, .18, 0, .08, .99), gripR=(.05, .12))
    lcL = dict(armL=(.10, -.84, .36, -.72, -.46, .42), handL=(-.82, -.40, .38, 0, -.92, .38), gripL=(.10, .18))
    face = dict(armL=(.62, -.55, .30, -.42, .82, .38), handL=(-.35, .88, .28, 0, 0, 1), gripL=(.05, .10),
                armR=(-.62, -.55, .30, .42, .82, .38), handR=(.35, .88, .28, 0, 0, 1), gripR=(.05, .10))
    # beat 1: HIGH FRAME (main accent)
    a0 = dict(hip=(.055, -.075, .012), hrot=(-2, -8, -5), torso=(-5, -12, -6), head=(-3, -16, -7),
              footL=fi, footR=to, **hiR, **lcL)
    # and 1: rebound down, silhouette holds
    a0v = dict(hip=(.045, -.125, .010), hrot=(3, -6, -2), torso=(5, -10, -2), head=(0, -12, -3),
               footL=fi, footR=F(-.32, .02, 0, -42, 6),
               armR=(-.82, .50, .26, -.38, .90, .20), handR=(-.30, .92, .20, 0, .08, .99), gripR=(.05, .12), **lcL)
    # beat 2: FRAME POP (body hit; arms keep their shape, weight to the outer leg)
    a1 = dict(hip=(-.060, -.120, .008), hrot=(5, -8, -6), torso=(9, -10, -7), head=(8, -12, -5),
              footL=ti, footR=fo,
              armR=(-.86, .52, .10, -.30, .95, .10), handR=(-.30, .93, .14, 0, .08, .99), gripR=(.05, .12), **lcL)
    # and 2: rebound, hands pass the sternum, palms in, elbows leading
    a1v = dict(hip=(0, -.080, .006), hrot=(3, -3, 0), torso=(5, -4, 0), head=(0, -5, 0),
               footL=F(.10, .02, 0, 10, 12), footR=fo,
               armL=(.34, -.76, .46, -.36, .52, .75), handL=(-.25, .62, .62, 0, -.3, -.95), gripL=(.08, .14),
               armR=(-.34, -.76, .46, .36, .52, .75), handR=(.25, .62, .62, 0, -.3, -.95), gripR=(.08, .14))
    # beat 3: CROWN / FACE FRAME (second accent, unison)
    a2 = dict(hip=(0, -.045, .015), hrot=(-5, 0, 2), torso=(-8, 0, 3), head=(-7, -4, -8),
              footL=fi, footR=fo, **face)
    # and 3: elbows peel down, wrists flick open, hips sink toward the inner leg
    a2v = dict(hip=(.040, -.105, .010), hrot=(2, -3, 0), torso=(5, -5, -1), head=(-2, -6, -3),
               footL=fi, footR=fo,
               armR=(-.72, -.42, .52, -.20, .48, .84), handR=(.10, .55, .72, 0, -.4, .9), gripR=(.06, .12),
               armL=(.50, -.62, .52, -.10, -.15, .96), handL=(-.12, -.20, .95, 0, -.8, .3), gripL=(.08, .14))
    # beat 4: LOW BLADE LOCK (low hit; outer arm cuts low, inner hand at the waist)
    loR = dict(armR=(-.55, -.72, .28, -.82, .12, .45), handR=(-.86, .18, .42, -.15, -.45, .88), gripR=(.05, .10))
    a3 = dict(hip=(.060, -.140, .012), hrot=(2, -8, -7), torso=(5, -14, -8), head=(4, -16, -8),
              footL=fi, footR=fo, **loR, **lcL)
    # and 4: rebound, outer elbow lifts first, forearm arcs up/out to HIGH, inner hand glued at the waist
    a3v = dict(hip=(.030, -.065, .010), hrot=(-2, -6, 0), torso=(-2, -8, -2), head=(-2, -10, -2),
               footL=fi, footR=fo,
               armR=(-.78, .34, .30, -.62, .62, .48), handR=(-.52, .74, .30, 0, .08, .99), gripR=(.05, .12), **lcL)
    st = [(0, "hit", .28, a0), (.5, "via", 0, a0v), (1, "hit", .28, a1), (1.5, "via", 0, a1v),
          (2, "hit", .26, a2), (2.5, "via", 0, a2v), (3, "hit", .28, a3), (3.5, "via", 0, a3v)]
    if who == "P":
        st = [(b, k, g, flip(d)) for b, k, g, d in st]
    f, lag = phrase(51, st, clock, loop=4.)
    return dict(S=S, t=t, f=f, lag=lag, knee=(.30, .30), ik={"L": [], "R": []})


def grapevine(who, right=True):
    """written travelling to his left (stage right to left for the crowd's eye); the other way is the mirror image"""
    S = 1. if who == "J" else .86; t, clock = looped(); wr = lambda sh: np.mod(clock(sh), 4.)
    opn = lambda sx: (sx * .92, -.02, .38, sx * .93, .22, .28); oh = lambda sx: (sx * .88, .40, .25, sx * .15, -.55, .80); V_ = lambda sx: (sx * .56, .80, .22, sx * .40, .90, .16); vh = lambda sx: (sx * .35, .93, .1, 0, 0, 1)
    side = dict(hip=(.045 if who == "J" else .0, -.115, .0), hrot=(3, 4, -9), torso=(2, 8, 11), head=(-4, 34, -5), armL=opn(1), armR=opn(-1), handL=oh(1), handR=oh(-1), gripL=(.0, .08), gripR=(.0, .08))
    behind = dict(hip=(-.01, -.085, -.02), hrot=(4, -30, 7), torso=(6, 20, -9), head=(-3, 2, 5), armR=(-.36, -.52, .78, .86, .12, .50), handR=(.94, .20, .25, 0, -.9, -.4), armL=(.84, -.46, .28, .90, -.30, .32), handL=(.85, .35, .35, .1, -.9, .3))
    high = dict(hip=(.045, -.060, .02), hrot=(-5, 6, 11), torso=(-12, -6, -10), head=(-13, 20, 4), armL=V_(1), armR=(-.44, .88, .18, -.24, .96, .12), handL=vh(1), handR=vh(-1), gripL=(-.08, -.02), gripR=(-.08, -.02))
    clap = dict(hip=(.0, -.155, .01), hrot=(10, 30, -8), torso=(17, -14, 9), head=(3, -4, 9), armL=(.44, -.56, .70, -.66, .34, .67), armR=(-.44, -.56, .70, .66, .34, .67), handL=(-.12, .80, .58, -1, -.1, 0), handR=(.12, .80, .58, 1, -.1, 0), gripL=(.05, .10), gripR=(.05, .10))
    e = -.05; st = [(e, "hit", .40, side), (.52, "via", 0, dict(hip=(.03, -.06, .0), hrot=(0, -14, 0), torso=(0, 14, 2))), (1 + e, "hit", .38, behind), (1.52, "via", 0, dict(hip=(.02, -.115, .0), hrot=(4, -8, 2), torso=(5, 6, 0), armR=(-.55, -.30, .78, .10, .55, .83), armL=(.62, -.35, .70, .20, .55, .81))), (2 + e, "hit", .40, high), (2.52, "via", 0, dict(hip=(.03, -.07, .0), hrot=(0, 14, 0), torso=(4, -6, 0))), (3 + e, "hit", .36, clap), (3.55, "via", 0, dict(hip=(.03, -.09, .0), hrot=(4, 12, -2), torso=(8, -2, 3)))]
    f, lag = phrase(51, st, clock, loop=4.); v = (-TRAVEL / S, 0); a = .30 / S; q = (.055 if who == "J" else .035) / S
    f["footL"] = feet([(0, 1.22, a, 0, 14), (2, 3.22, a, 0, 14)], wr, v, .07, 30); f["footR"] = feet([(1, 2.22, q, -.17, -10), (3, 4.22 - 1e-6, q, .19, -4)], lambda sh: np.mod(clock(sh) - .5, 4.) + .5, v, .08, 34)
    b = wr(.022); on = ss(2.62, 2.93, b) * ss(3.42, 3.14, b); cl = lambda sx: [(on, ("chest", (sx * .040, .06, .37)))]
    if not right:
        g = dict(f); mir = {"hip": A([-1, 1, 1]), "hrot": A([1, -1, -1]), "torso": A([1, -1, -1]), "head": A([1, -1, -1]), "arm": A([-1, 1, 1, -1, 1, 1]), "hand": A([-1, 1, 1, -1, 1, 1]), "grip": A([1, 1]), "foot": A([-1, 1, 1, -1, 1])}
        for c in CH: s_ = c if c[-1] not in "LR" else c[:-1] + "RL"["LR".index(c[-1])]; f[c] = (lambda g_, k: lambda sh: g_(sh) * mir[k.rstrip("LR")])(g[s_], c)
    return dict(S=S, t=t, f=f, lag=dict(lag, foot=0), knee=(.20, .20), ik={"L": cl(1), "R": cl(-1)})


def blow_kiss(who):
    T = 49; t = np.arange(T) / 30.; F = lambda x, z, l=0, y=0, h=0: (x, z, l, y, h); b = (t - .80) / B
    start = dict(hip=(0, -.02, 0), hrot=(0, 0, 0), torso=(2, 0, 0), head=(0, 0, 0), armL=DOWN(1), armR=DOWN(-1), handL=FWD(1), handR=FWD(-1), gripL=FLAT, gripR=FLAT, footL=F(.12, 0, 0, 12), footR=F(-.12, 0, 0, -12))
    sweep = dict(hip=(-.07, -.065, 0), hrot=(4, -4, -9), torso=(2, 10, 6), head=(-4, 26, 3), armL=(.80, -.30, .52, .52, .38, .76), handL=(.45, .75, .48, 0, .5, -.85), armR=HIP(-1), handR=HH(-1), footL=F(.15, .05, 0, 22, 26), footR=F(-.12, 0, 0, -16))
    kiss = dict(hip=(-.105, -.075, .0), hrot=(6, -12, -14), torso=(9, -6, 13), head=(9, 4, 11), armL=(.62, -.42, .66, -.62, .74, .22), handL=(-.50, .84, -.12, -.30, -.25, -1), gripL=(.10, .22), footL=F(.15, .05, 0, 26, 34))
    puck = dict(hip=(-.085, -.120, -.01), hrot=(9, -8, -8), torso=(14, -4, 8), head=(15, 6, 8))
    throw = dict(hip=(.115, -.072, .03), hrot=(-5, 16, 16), torso=(-12, 22, -15), head=(-13, 24, -10), armL=(.76, .28, .58, .74, .50, .45), handL=(.78, .30, .55, -.2, .9, .1), gripL=(-.10, -.04), footL=F(.14, .0, 0, 22), footR=F(-.33, .04, 0, -34, 46))
    linger = dict(hip=(.105, -.076, .02), torso=(-9, 20, -13), head=(-8, 22, -14), armL=(.80, .10, .58, .80, .32, .50), handL=(.80, -.10, .58, -.1, .95, .2), gripL=(.05, .20), footR=F(-.33, .04, 0, -34, 42))
    st = [(-1.9, "soft", 0, start), (-1.28, "via", 0, sweep), (-.72, "soft", .45, kiss), (-.30, "via", 0, puck), (0, "hit", .30, throw), (.85, "soft", .5, linger), (1.90, "soft", .72, start)]
    f, lag = phrase(T, st, lambda sh: (t - sh - .80) / B); on = ss(-1.15, -.74, b) * ss(-.10, -.30, b); hp = ss(-1.5, -1.1, b) * ss(1.70, 1.30, b)
    return dict(S=1., t=t, f=f, lag=lag, knee=(.32, .32), ik={"L": [(on, ("head", LIPS, -.165))], "R": [(hp, ("hips", (-.215, .11, -.045)))]})
LIPS = (.0, .055, .165)                                                                                              # just off his lips, from the head joint


def dance(who):
    """The groove they dance between the set pieces (replaces the old loop that just waved its hands up and down): 4 beats, a side
    point with the hand on the hip, a scoop through the knees, the lunge and high point on the other side, a goalpost pop up
    (elbows out, forearms up), a roll down, then a low open snap. One stance, the heels pop and drop: no sliding feet."""
    S = 1. if who == "J" else .86; t, clock = looped()
    F = lambda x, z, l=0, y=0, h=0: (x, z, l, y, h)
    FL = lambda h=0: F(.12, 0, 0, 10, h); FR = lambda h=0: F(-.28, .04, 0, -22, h)                 # planted stance: left under him, right out to his right
    p0 = dict(hip=(.085, -.080, .012), hrot=(-2, -6, 9), torso=(1, -16, -10), head=(-5, -26, 7),
              armR=(-.86, -.26, .44, -.90, -.22, .38), handR=(-.82, -.36, .44, .05, -.15, .99), gripR=(.12, .18),
              armL=HIP(1), handL=HH(1), gripL=(.30, .45), footL=FL(0), footR=FR(44))
    p0v = dict(hip=(.0, -.145, -.005), hrot=(7, -2, 2), torso=(11, -4, -2), head=(3, -4, 1),
               armR=(-.62, -.10, .78, -.20, .10, .97), handR=(-.15, .30, .94, .1, .1, .99), gripR=(.20, .30),
               armL=(.56, -.20, .80, .10, .20, .97), handL=(.0, .35, .93, -.1, .1, .99), gripL=(.20, .30),
               footL=FL(12), footR=FR(28))
    p1 = dict(hip=(-.125, -.115, .018), hrot=(2, 10, -12), torso=(-2, 24, 13), head=(-6, 30, -8),
              armL=(.60, .62, .48, .74, .60, .28), handL=(.70, .60, .35, -.05, -.2, .98), gripL=(.10, .16),
              armR=(-.30, -.78, .54, .46, -.60, .64), handR=(.42, -.64, .62, .15, .05, .99), gripR=(.14, .22),
              footL=FL(42), footR=FR(0))
    p1v = dict(hip=(-.02, -.150, -.008), hrot=(10, 4, -2), torso=(14, 8, 2), head=(4, 8, -1),
               armL=(.76, -.16, .64, .10, .44, .89), handL=(.0, .55, .84, -.1, .05, .99), gripL=(.30, .40),
               armR=(-.72, -.10, .68, -.10, .55, .83), handR=(-.1, .6, .8, .1, .05, .99), gripR=(.30, .40),
               footL=FL(20), footR=FR(12))
    p2 = dict(hip=(.015, -.035, .022), hrot=(-7, 0, 2), torso=(-11, 0, -2), head=(-9, 0, 0),
              armL=(.84, .10, .28, .46, .80, .30), handL=(.42, .82, .30, .05, 0, .99), gripL=(.05, .12),
              armR=(-.84, .10, .28, -.46, .80, .30), handR=(-.42, .82, .30, -.05, 0, .99), gripR=(.05, .12),
              footL=FL(0), footR=FR(0))
    p2v = dict(hip=(0, -.155, -.02), hrot=(15, 0, 0), torso=(20, 0, 0), head=(9, 0, 0),
               armL=(.56, -.46, .69, .22, -.18, .96), handL=(.1, -.2, .97, 0, .1, .99), gripL=(.15, .22),
               armR=(-.56, -.46, .69, -.22, -.18, .96), handR=(-.1, -.2, .97, 0, .1, .99), gripR=(.15, .22),
               footL=FL(0), footR=FR(0))
    p3 = dict(hip=(0, -.095, .015), hrot=(-4, 0, 0), torso=(-6, 0, 0), head=(-6, 0, 0),
              armL=(.80, -.42, .43, .86, -.30, .42), handL=(.84, -.28, .46, .05, .15, .98), gripL=(.08, .15),
              armR=(-.80, -.42, .43, -.86, -.30, .42), handR=(-.84, -.28, .46, -.05, .15, .98), gripR=(.08, .15),
              footL=FL(0), footR=FR(0))
    p3v = dict(hip=(.03, -.140, -.005), hrot=(6, -4, 3), torso=(9, -10, -4), head=(2, -12, 2),
               armR=(-.64, -.20, .74, -.74, .10, .66), handR=(-.6, .0, .8, .02, -.05, .99), gripR=(.12, .20),
               armL=(.60, -.40, .70, -.05, -.10, .99), handL=(-.10, -.20, .97, -.1, .1, .99), gripL=(.30, .40),
               footL=FL(4), footR=FR(38))
    st = [(0, "hit", .28, p0), (.66, "via", 0, p0v), (1, "hit", .28, p1), (1.66, "via", 0, p1v), (2, "hit", .28, p2), (2.66, "via", 0, p2v),
          (3, "hit", .28, p3), (3.66, "via", 0, p3v)]
    f, lag = phrase(51, st, clock, loop=4.)
    return dict(S=S, t=t, f=f, lag=lag, knee=(.34, .34), ik={"L": [], "R": []})


MOVES = {"dance": dance, "vogue": vogue, "disco_point": disco, "duo_hipbump": bump, "run_man": run_man, "floss": floss, "grapevine_r": grapevine, "grapevine_l": lambda w: grapevine(w, False), "blow_kiss": blow_kiss}
WRIST_MAX = float(os.environ.get("WRIST_MAX", "70"))                                                                   # degrees the hand may fold off the forearm
def wrist_limit(fw, k, sx):
    """the fingers direction is a world aim: when the hand lags a fast arm swing it can point back along the forearm. Rotate it about the
    wrist until the bend is WRIST_MAX, keeping the palm normal; the rest pose sits at 4-6 degrees."""
    if WRIST_MAX <= 0: return k
    k = k.copy(); d = unit(k[:, :3]); cs = (fw * d).sum(1); over = cs < np.cos(rad(WRIST_MAX))
    if over.any():
        ax = unit(np.cross(fw[over], d[over])); th = np.arccos(np.clip(cs[over], -1, 1)) - rad(WRIST_MAX)
        d[over] = R.from_rotvec(-ax * th[:, None]).apply(d[over]); k[over, :3] = d[over]
    return k
def pose(name, who, I, RQ, RT, ORD, PAR, grest, fk):
    c = MOVES[name](who); S, t, f_, lg = c["S"], c["t"], c["f"], c["lag"]; T = len(t); c.update({k: f_[k](lg[k]) for k in ("hip", "hrot", "torso", "head")}); one = np.ones(T); G0 = {i: grest(i) for i in ORD}
    L = {i: R.from_quat(np.tile(RQ[i].as_quat(), (T, 1))) for i in ORD}; P = {i: np.tile(RT[i], (T, 1)) for i in ORD}
    eul = lambda e: R.from_rotvec(np.outer(rad(e[:, 1]), Y)) * R.from_rotvec(np.outer(rad(e[:, 2]), Z)) * R.from_rotvec(np.outer(rad(e[:, 0]), X))
    def setg(n, r): i = I[n]; L[i] = fk(L, P)[0][PAR[i]].inv() * r * G0[i][0]
    hp = I["hips"]; pr, pp = fk(L, P); pj = PAR[hp]; P[hp] = pr[pj].inv().apply(G0[hp][1] + c["hip"] * S - pp[pj]); he = c["hrot"]; to = c["torso"]; hd = c["head"]; setg("hips", eul(he))
    e = lambda k, p=0: he * A([1 - k, 1 - k, 1 - k]) + to * k                                                          # the back runs from the hips' lean to the chest's
    setg("spine", eul(e(.45))); setg("chest", eul(e(.8))); setg("chest_up", eul(e(1.))); setg("neck", eul(to * .45 + hd * .5)); setg("head", eul(to * .10 + hd))
    def two(a, m, end, tgt, pole, r0):
        """bones a, m: joint `end` onto tgt, bending toward pole (at rest they bend toward r0)"""
        a, m, end = I[a], I[m], I[end]; p0 = fk(L, P)[1][a]; l1, l2 = np.linalg.norm(G0[m][1] - G0[a][1]), np.linalg.norm(G0[end][1] - G0[m][1]); v = tgt - p0; d = np.clip(np.linalg.norm(v, axis=1), abs(l1 - l2) + .01, (l1 + l2) * .997); u = unit(v)
        q = unit(pole - (pole * u).sum(1, keepdims=True) * u); k = np.clip((l1 ** 2 + d ** 2 - l2 ** 2) / (2 * l1 * d), -1, 1); el = p0 + u * (l1 * k)[:, None] + q * (l1 * np.sqrt(1 - k * k))[:, None]; en = p0 + u * d[:, None]
        for i, w, s0, s1 in ((a, el - p0, G0[a][1], G0[m][1]), (m, en - el, G0[m][1], G0[end][1])): L[i] = fk(L, P)[0][PAR[i]].inv() * R.from_matrix(frame(w, q) @ np.swapaxes(frame((s1 - s0)[None], r0[None]), 1, 2)) * G0[i][0]
    for q, sx in (("L", 1), ("R", -1)):
        ft = f_["foot" + q](lg["foot"]); i = I["foot." + q]; a0 = G0[i][1]; toe = G0[I["toe." + q]][1] - a0; h = rad(ft[:, 4]); turn = R.from_rotvec(np.outer(rad(ft[:, 3]), Y)); r = turn * R.from_rotvec(np.outer(h, X))     # the heel comes up about the ball of the foot
        tg = np.stack([ft[:, 0] * S, a0[1] + ft[:, 2] * S, a0[2] + ft[:, 1] * S], 1) + turn.apply(np.tile(toe, (T, 1))) - r.apply(np.tile(toe, (T, 1)))
        rl = sum(np.linalg.norm(G0[I[y + "." + q]][1] - G0[I[x_ + "." + q]][1]) for x_, y in (("thigh", "shin"), ("shin", "foot"))); far_ = np.linalg.norm(tg - fk(L, P)[1][I["thigh." + q]], axis=1) - rl * .997
        if far_.max() > .004: print("  LEG TOO SHORT", who, name, q, "frame", int(far_.argmax()), "by %.1f cm, frames over: %d" % (far_.max() * 100, (far_ > .004).sum()))
        kx = c["knee"][0 if q == "L" else 1]; two("thigh." + q, "shin." + q, "foot." + q, tg, turn.apply(np.outer(one, Z)) + np.outer(one, X * sx * kx), Z); L[i] = fk(L, P)[0][PAR[i]].inv() * r * G0[i][0]
    fn = lambda f, k, q: I.get("%s.%d.%s" % (f, k, q), None) if "index.1.L" in I else I.get("%s_%d.%s" % (f, k, q), None)
    for q, sx in (("L", 1), ("R", -1)):
        a, m, ha = (I[x + q] for x in ("upperarm.", "forearm.", "hand.")); gr, gp = fk(L, P); p0 = gp[a]; l1, l2 = np.linalg.norm(G0[m][1] - G0[a][1]), np.linalg.norm(G0[ha][1] - G0[m][1]); u, f = unit(f_["arm" + q](lg["arm"])[:, :3]), unit(f_["arm" + q](lg["fore"])[:, 3:]); el = p0 + u * l1; w = el + f * l2
        iks = c["ik"][q]
        for wt, at in (iks if isinstance(iks, list) else [iks]):
            if at is None: continue
            o = np.asarray(at[1], float); o = np.tile(o * S, (T, 1)) if o.ndim == 1 else o
            if at[0] is None: tg = o                                                                             # a place on the stage, not on himself
            else: j = I[at[0]]; tg = gp[j] + (gr[j] * G0[j][0].inv()).apply(o); tg = tg + (unit(f_["hand" + q](lg["hand"])[:, :3]) * at[2] * S if len(at) > 2 else 0); w = w + (tg - w) * wt[:, None]
        ax = unit(w - p0); bend = (el - p0) - ((el - p0) * ax).sum(1, keepdims=True) * ax; two("upperarm." + q, "forearm." + q, "hand." + q, w, bend / l1 + .12 * A([sx * .6, -.5, -.6]), -Z)
        if "roll" in c:                                                                                 # upper arm rolled about itself, forearm rolled back: same pose, but it blends with the clip before
            z = R.from_rotvec(np.outer(rad(c["roll"][q]), Y)); L[a] = L[a] * z; L[m] = z.inv() * L[m]
        k = f_["hand" + q](lg["hand"]); f0 = G0[fn("middle", 1, q)][1] - G0[ha][1]; n0 = np.cross(f0, G0[fn("index", 1, q)][1] - G0[fn("pinky", 1, q)][1]); n0 = unit(n0 * -np.sign(n0[0] * sx)); gr, gp = fk(L, P); k = wrist_limit(unit(gp[ha] - gp[m]), k, sx); L[ha] = gr[PAR[ha]].inv() * R.from_matrix(frame(k[:, :3], k[:, 3:]) @ np.swapaxes(frame(f0[None], n0[None]), 1, 2)) * G0[ha][0]
        cx = unit(np.cross(f0, n0)); gk = f_["grip" + q](lg["grip"])                                                                  # fingers close toward the palm
        for fg in ("index", "middle", "ring", "pinky"):
            g = f_["grip" + q](lg["grip"] + {"index": 0, "middle": .012, "ring": .024, "pinky": .036}[fg])[:, 0 if fg == "index" else 1]
            for n, dg in ((1, 72), (2, 88), (3, 55)): i = fn(fg, n, q); L[i] = RQ[i] * R.from_rotvec(np.outer(rad(dg) * g, G0[i][0].inv().apply(cx)))
        g = gk[:, 1]
        if who == "J":                                                                                  # his thumb folds over the fingers (solved for this hand, rest axes, left side)
            for n, v in ((1, (-.35, -.14, .22)), (2, (.78, -.04, .11)), (3, (.74, -.06, .02))): i = fn("thumb", n, q); L[i] = RQ[i] * R.from_rotvec(np.outer(ss(0, 1, g), G0[i][0].inv().apply(A(v) * A([1, sx, sx]))))
        else:
          for n, dg in ((2, 30), (3, 45)): i = fn("thumb", n, q); L[i] = RQ[i] * R.from_rotvec(np.outer(rad(dg) * np.clip(g, 0, 1), G0[i][0].inv().apply(cx)))
    return t, L, P

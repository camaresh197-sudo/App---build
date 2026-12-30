"""His walk and run, from the user's two drawings: walk = contact, down, passing, up; run = contact, down, push, passing, up, airborne ("on 6's").
pose("walk:.25"), t = 0..1 round the whole cycle (two steps), left heel lands at 0. Needs posing.use(arm). A planted foot turns about its heel or the ball of the foot, which moves back at one steady speed: no sliding."""
import math
import numpy as np
from posing import *
import posing
SECONDS = dict(walk=1.0, run=.5); HERS = dict(walk=3, run=2)      # one cycle of his, and how many of hers fit in it
# per foot, evenly spaced round the cycle: (forward of its rest place, height, heel up in degrees); "on" = how many of them stand on the ground
WALK = dict(on=4.6, foot=[(.330, 0, -24), (.165, 0, -1), (.0, 0, 0), (-.165, 0, 20), (-.330, 0, 46), (-.450, .045, 74), (-.210, .155, 58), (.150, .120, 26)],
            z=(-.042, -.074, -.008, .022), lean=(4, 6, 2, 1), wide=.118)
RUN = dict(on=4.3, foot=[(.330, 0, -14), (.122, 0, 0), (-.086, 0, 4), (-.294, 0, 26), (-.502, 0, 60), (-.690, .165, 84), (-.660, .430, 104), (-.520, .440, 100), (-.200, .330, 72), (.120, .300, 40), (.390, .300, 12), (.470, .160, -10)],
           z=(-.062, -.130, -.112, -.045, .000, -.004), lean=(20, 22, 22, 21, 24, 22), wide=.135)
SPEED = dict(walk=.165 * 8 / SECONDS["walk"], run=.208 * 12 / SECONDS["run"])      # metres a second over the ground
REACH = []


def cyc(v, t):
    """smooth and endless through evenly spaced values"""
    v = np.asarray(v, float); n = len(v); u = (t % 1) * n; i = int(u); u -= i; a, b, c, d = [v[(i + j) % n] for j in (-1, 0, 1, 2)]; return b + .5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a)))


def foot(s, f, up, pitch, x, yaw, knee, toe=None):
    """the ball (heel up) or heel (toes up) of the foot stands f metres forward and up metres high"""
    a = REST_("foot_" + s); b = REST_("ball_" + s); r = Vector((0, b.y - a.y, .035 - a.z)) if pitch > 0 else Vector((0, .055, .035 - a.z)); Q = Quaternion((0, 0, 1), math.radians(yaw)) @ Quaternion((1, 0, 0), math.radians(pitch)); at = a + Quaternion((0, 0, 1), math.radians(yaw)) @ r + Vector((x, -f, up)) - Q @ r
    up_(); h = H("thigh_" + s); REACH.append((at - h).length / ((REST_("calf_" + s) - REST_("thigh_" + s)).length + (a - REST_("calf_" + s)).length)); limb("thigh_" + s, "calf_" + s, "foot_" + s, at, knee); level("foot_" + s, pitch, yaw)
    if pitch > 0: turn("ball_" + s, "x", -pitch * .92 * (max(0, 1 - up / .05) if toe is None else toe))      # toe: how much of the bend is left, where height alone would let go in one frame


REST_ = lambda n: posing.REST[n].translation


def arm_swing(s, upper, bend, out, inn=0.0, down=6):
    """upper arm this many degrees forward of hanging, elbow bent by bend; inn = how far the forearm crosses in front"""
    k = 1 if s == "l" else -1; f, g = math.radians(upper), math.radians(upper + bend); swing("clavicle_" + s, Quaternion((0, 1, 0), math.radians(down * k)) @ Quaternion((0, 0, 1), math.radians(-.14 * upper * k))); aim("upperarm_" + s, "lowerarm_" + s, (out * k, -math.sin(f), -math.cos(f))); aim("lowerarm_" + s, "hand_" + s, ((.03 - inn) * k, -math.sin(g), -math.cos(g)))


def pose(name):
    kind, t = name.split(":"); t = float(t) % 1; run_ = kind == "run"; K = RUN if run_ else WALK; h = (t * 2) % 1; n = len(K["foot"]); c, s_ = math.cos(2 * math.pi * t), math.sin(2 * math.pi * t); lean = float(cyc(K["lean"], h)); sway = .012 if run_ else .020
    turn("pelvis", "loc", (sway * math.sin(2 * math.pi * (t + .02)), 0, float(cyc(K["z"], h)))); turn("pelvis", "x", lean * .5); turn("pelvis", "z", (-9 if run_ else -6) * c); turn("pelvis", "y", (3.5 if run_ else 3.0) * math.sin(2 * math.pi * (t + .02)))
    turn("spine_01", "x", lean * .28); turn("spine_01", "y", -2.0 * s_); turn("spine_02", "x", lean * .22); tw = math.cos(2 * math.pi * (t - .02)); turn("spine_01", "z", (8 if run_ else 5) * tw); turn("spine_02", "z", (12 if run_ else 7) * tw); turn("neck_01", "z", (-6 if run_ else -3) * tw); turn("head", "z", (-5 if run_ else -3) * tw); turn("neck_01", "x", -lean * .12); turn("head", "x", -lean * .42)
    late = math.sin(4 * math.pi * (t - (.10 if run_ else .16))); turn("prop_backpack", "x", (2.6 if run_ else 1.0) * late); turn("prop_backpack", "loc", (0, 0, (.007 if run_ else .003) * late)); [turn("hair_" + b, "x", (5 if run_ else 1.5) * late) for b in ("front", "top", "back")]
    for s, o in (("l", 0), ("r", .5)):
        k = 1 if s == "l" else -1; p = (t - o) % 1; f, up, pitch = [float(cyc([q[i] for q in K["foot"]], p)) for i in range(3)]; q = p * n
        line = lambda u: K["foot"][0][0] + (K["foot"][1][0] - K["foot"][0][0]) * u; on = K["on"]
        if q < on: f, up = line(q), 0.0                                     # on the ground: one steady speed
        elif q < on + 1: e = 1 - q + on; e = e * e * (3 - 2 * e); f += (line(on) - float(cyc([v[0] for v in K["foot"]], on / n))) * e; up -= float(cyc([v[1] for v in K["foot"]], on / n)) * e
        foot(s, f, max(up, 0), pitch, -K["wide"] * k, (4 if run_ else 6) * k, (.10 * k, -1, 0))
        w = -math.cos(2 * math.pi * (p - (.03 if run_ else .05)))                # the arm goes with the other leg; widest just after the step
        by = 1 - abs(w)                                                           # clear of the hip as it passes
        if run_: arm_swing(s, -28 + 50 * w, 86 + 16 * w, .27 + .10 * by, .10 + .17 * w - .10 * by); curl(s, 50)
        else: arm_swing(s, -7 + 33 * w, 17 + 12 * max(w, 0), .19 + .09 * by, .06 * w - .05 - .05 * by); curl(s, 17)
    up_()


if __name__ == "__main__": print(SPEED)

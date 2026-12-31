"""His walk and run, from the user's two clips: walk = the basketball referee (hips back, chest up, long reaching steps on soft knees, the back shin flicked up level, a fist punched out in front);
run = the skipping kid (a hop on every step, high knee, heel flicked out, elbows up with floppy hands, the body tipping from side to side).
pose("walk:.25"), t = 0..1 round the whole cycle (two steps), left heel lands at 0. Needs posing.use(arm). A planted foot turns about its heel or the ball of the foot, which moves back at one steady speed: no sliding."""
import math
import numpy as np
from posing import *
import posing
SECONDS = dict(walk=.70, run=.80); HERS = dict(walk=2, run=2); HER = dict(walk="trot", run="run")      # one cycle of his, how many of hers fit in it, and which gait of hers
# per foot, evenly spaced round the cycle: (forward of its rest place, height, heel up in degrees); "on" = how many of them stand on the ground
WALK = dict(on=6.3, foot=[(.410, 0, -26), (.285, 0, -5), (.160, 0, 0), (.035, 0, 0), (-.090, 0, 6), (-.215, 0, 22), (-.340, 0, 48), (-.455, .170, 84), (-.450, .330, 104), (-.300, .290, 88), (-.010, .120, 42), (.270, .070, 2)],
            z=(-.112, -.098, -.052, -.066, -.122, -.128), wide=.105)
RUN = dict(on=3.1, foot=[(.280, 0, -4), (.058, 0, 0), (-.164, 0, 16), (-.386, 0, 54), (-.560, .220, 88), (-.560, .440, 112), (-.400, .520, 108), (-.080, .460, 76), (.250, .470, 34), (.440, .440, 4), (.470, .280, -14), (.390, .110, -12)],
           z=(-.070, -.150, -.050, .062, .100, .050), wide=.115)
SPEED = dict(walk=.125 * 12 / SECONDS["walk"], run=.222 * 12 / SECONDS["run"])      # metres a second over the ground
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


def feet(K, t, yaw, knee):
    n = len(K["foot"])
    for s, o in (("l", 0), ("r", .5)):
        k = 1 if s == "l" else -1; p = (t - o) % 1; f, up, pitch = [float(cyc([q[i] for q in K["foot"]], p)) for i in range(3)]; q = p * n
        line = lambda u: K["foot"][0][0] + (K["foot"][1][0] - K["foot"][0][0]) * u; on = K["on"]
        if q < on: f, up = line(q), 0.0                                     # on the ground: one steady speed
        elif q < on + 1: e = 1 - q + on; e = e * e * (3 - 2 * e); f += (line(on) - float(cyc([v[0] for v in K["foot"]], on / n))) * e; up -= float(cyc([v[1] for v in K["foot"]], on / n)) * e
        out = K.get("out", 0) * math.exp(-((p * n - 5.6) / 1.5) ** 2); foot(s, f, max(up, 0), pitch, (-K["wide"] + out) * k, yaw * k, (knee(p) * k, -1, 0))


def mix(a, b, w): return Vector(a).lerp(Vector(b), w)


def walk_(t):
    K = WALK; h = (t * 2) % 1; c, s_ = math.cos(2 * math.pi * t), math.sin(2 * math.pi * t); sit = float(cyc((.8, .5, .1, .3, 1, 1), h))      # sit: how far the hips are pushed back, most as he reaches
    turn("pelvis", "loc", (.026 * math.sin(2 * math.pi * (t + .02)), .030 + .045 * sit, float(cyc(K["z"], h)))); turn("pelvis", "x", 15 + 11 * sit); turn("pelvis", "z", -10 * c); turn("pelvis", "y", 5 * math.sin(2 * math.pi * (t + .02)))
    turn("spine_01", "x", -5 - 2 * sit); turn("spine_02", "x", -6 - 2 * sit); turn("spine_03", "x", -3); turn("spine_01", "y", -3.5 * s_); turn("spine_02", "y", -2 * s_); tw = math.cos(2 * math.pi * (t - .02)); turn("spine_01", "z", 8 * tw); turn("spine_02", "z", 13 * tw); turn("neck_01", "z", -6 * tw); turn("head", "z", -5 * tw); turn("neck_01", "x", 1); turn("head", "x", -2 - 5 * sit)
    late = math.sin(4 * math.pi * (t - .16)); turn("prop_backpack", "x", 1.8 * late); turn("prop_backpack", "loc", (0, 0, .004 * late)); [turn("hair_" + b, "x", 2.5 * late) for b in ("front", "top", "back")]
    feet(K, t, 7, lambda p: .12)
    for s, o in (("l", 0), ("r", .5)):
        p = (t - o) % 1; w = -math.tanh(1.7 * math.cos(2 * math.pi * (p - .05))) / math.tanh(1.7); by = 1 - abs(w); arm_swing(s, 3 + 38 * w, 50 + 22 * w + 30 * by, .27 + .17 * by, .10 * w + .02 * by); curl(s, 62)      # the arm hangs at each end of the swing a moment


def run_(t):
    K = RUN; h = (t * 2) % 1; c, s_ = math.cos(2 * math.pi * t), math.sin(2 * math.pi * t); tip = math.sin(2 * math.pi * (t + .03)); hop = float(cyc((.25, .0, .15, .75, 1, .70), h))
    turn("pelvis", "loc", (.050 * tip, .02, float(cyc(K["z"], h)))); turn("pelvis", "x", 8 - 4 * hop); turn("pelvis", "z", -12 * c); turn("pelvis", "y", 7 * tip)
    turn("spine_01", "x", 5 - 7 * hop); turn("spine_02", "x", 5 - 7 * hop); [turn(b, "y", 6 * tip) for b in ("spine_01", "spine_02")]; tw = math.cos(2 * math.pi * (t - .04)); turn("spine_01", "z", 9 * tw); turn("spine_02", "z", 12 * tw)
    turn("neck_01", "y", -4 * math.sin(2 * math.pi * (t - .05))); turn("head", "y", -9 * math.sin(2 * math.pi * (t - .07))); turn("neck_01", "z", -7 * tw); turn("head", "z", -5 * tw); turn("head", "x", -12 + 9 * hop)
    late = math.sin(4 * math.pi * (t - .22)); turn("prop_backpack", "x", 5 * late); turn("prop_backpack", "loc", (0, 0, .013 * late)); [turn("hair_" + b, "x", 8 * late) for b in ("front", "top", "back")]
    feet(dict(K, out=.10), t, 8, lambda p: .15 + .40 * math.exp(-((p * 12 - 9) / 1.6) ** 2))
    for s, o in (("l", 0), ("r", .5)):
        k = 1 if s == "l" else -1; q = .5 + .5 * math.cos(2 * math.pi * (t - o - .36)); q = q * q * (3 - 2 * q); u = float(cyc((.12, .12, .42, .92, 1, .55), h))      # q: this arm goes across the face, the other fist goes up beside the ear; u: elbows thrown up with the hop, dropped with the landing
        X = lambda v: (v[0] * k, v[1], v[2]); up = mix(X((.84, -.42, -.30)), X((.76, -.62, .16)), q); fo = mix(X((-.02, -.62, .78)), X((-.86, -.46, .20)), q); lo = X((.56, .02, -.83)); lf = mix(X((.46, -.86, .16)), X((-.10, -.93, .34)), q)      # low, the hands stay above and outside the rising knee
        swing("clavicle_" + s, Quaternion((0, 1, 0), math.radians((6 - 15 * u) * k))); aim("upperarm_" + s, "lowerarm_" + s, mix(lo, up, u).normalized()); f = mix(lf, fo, u).normalized(); aim("lowerarm_" + s, "hand_" + s, f)
        flop = mix(X((0, -.25, -.95)), X((-.2, -.45, -.88)), u); aim("hand_" + s, "middle_01_" + s, mix(f, flop, .22 + .36 * q).normalized()); curl(s, 26 + 34 * (1 - q) * u)


def pose(name):
    kind, t = name.split(":"); (run_ if kind == "run" else walk_)(float(t) % 1); up_()


if __name__ == "__main__": print(SPEED)

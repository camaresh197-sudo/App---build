# New dance moves for the v42 rig (research-backed: waacking, vogue-fem dip, locking).
# Called from build_patrick.py after the v36-v41 action block, so make_action/turn/mirror exist.
# Axis rules from that block: X+ swings a limb's tip backward (front is -Y), Y+ swings toward his
# right (-X), Z twists. "_root": (dx, dz, dback) with dz = up. Every bone is keyed at identity by
# make_action, so a partial dict is enough.

# 1. Waacking overhead whip: the arm crosses overhead in three frames, stops dead for two, then the
#    other arm answers. The pose between whips is the move; the stop is hit, not eased.
def _whip(side, deg=155):
    s = 1 if side == "L" else -1
    return {"upperarm." + side: [("Y", -deg * s)], "forearm." + side: [("X", 12)],
            "hand." + side: [("Y", 38 * s)], "spine": [("Y", -13 * s)], "chest_up": [("Y", 6 * s)],
            "neck": [("Y", 7 * s)], "head": [("Y", 11 * s)], "_root": (0.02 * s, 0, 0)}
WHIP_MID = {"upperarm.L": [("Y", -70)], "forearm.L": [("X", 65)], "spine": [("Y", -6)], "head": [("Y", 5)]}
WHIP_MID_R = mirror(WHIP_MID)
make_action("whip", [(0, {}), (5, WHIP_MID), (8, _whip("L")), (10, _whip("L")), (16, WHIP_MID),
                     (21, WHIP_MID_R), (24, _whip("R")), (26, _whip("R")), (32, WHIP_MID_R), (36, {})],
            ground_opts={"lift": lambda f: 0.0})

# 2. Death drop (vogue-fem dip): chest lifts three frames early, then the body drops in four and
#    holds six. Hips ride back, one shin stays extended, the tail arm counterweights, the mohawk lags.
DIP_ANT = {"chest": [("X", -10)], "chest_up": [("X", -4)], "neck": [("X", 4)],
           "upperarm.L": [("Y", -28)], "upperarm.R": [("Y", 28)], "_root": (0, 0.03, 0)}
DIP = {"hips": [("X", 46)], "spine": [("X", 20)], "chest": [("X", 12)], "chest_up": [("X", 6)],
       "thigh.L": [("X", 92)], "shin.L": [("X", -66)], "foot.L": [("X", 18)],
       "thigh.R": [("X", 58)], "shin.R": [("X", -18)], "foot.R": [("X", 6)],
       "neck": [("X", 16)], "head": [("X", 18)], "jaw": [("X", 12)],
       "upperarm.L": [("Y", -52)], "upperarm.R": [("Y", 46)],
       "forearm.L": [("X", 30)], "forearm.R": [("X", 26)],
       "tail": [("X", -22)], "tail_tip": [("X", -14)], "belly": [("X", -10)],
       "_root": (0, -0.50, 0.06)}
DIP_RISE = {"hips": [("X", -20)], "spine": [("X", -10)], "thigh.L": [("X", 40)], "shin.L": [("X", -30)],
            "thigh.R": [("X", 24)], "head": [("X", 6)], "tail": [("X", -8)], "_root": (0, -0.12, 0.02)}
make_action("dead_drop", [(0, {}), (6, DIP_ANT), (10, DIP), (16, DIP), (24, DIP_RISE), (32, {})],
            ground_opts={"lift": lambda f: 0.0})

# 3. Locking point: the arm shoots out, everything freezes for three frames, then the wrist rolls a
#    full turn while the chest stays twisted toward the point.
POINT_UP = {"upperarm.L": [("X", -40)], "forearm.L": [("X", 30)], "chest": [("Z", 6)], "head": [("Y", 4)]}
POINT = {"upperarm.L": [("X", -88)], "forearm.L": [("X", 2)], "hand.L": [("Y", 0)],
         "chest": [("Z", 16)], "chest_up": [("Z", 6)], "neck": [("Y", -5)], "head": [("Y", 9)],
         "spine": [("Z", 6)], "upperarm.R": [("Y", 14)], "_root": (0, 0, 0)}
def _roll(a):
    d = dict(POINT); d["hand.L"] = [("Y", a)]; d["forearm.L"] = [("Y", a * 0.5)]
    return d
make_action("lock_point", [(0, {}), (6, POINT_UP), (9, POINT), (12, POINT),
                           (15, _roll(120)), (18, _roll(240)), (21, _roll(360)), (28, {})],
            ground_opts={"lift": lambda f: 0.0})
print("DANCE new actions: whip, dead_drop, lock_point")

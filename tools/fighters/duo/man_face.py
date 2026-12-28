"""Face shapes from MakeHuman expression units (CC0), named like Jake's, so the fight code can drive either face."""
from mh import target
U = "expression/units/caucasian/"; RAW = {}
def u(n):
    if n not in RAW: RAW[n] = target(U + n)
    return RAW[n]
def both(n, w): return {n % "left": w, n % "right": w}
SH = {
    "v_AA": {"mouth-open": .85, "mouth-elevation": .2}, "v_AE": {"mouth-open": .55, "mouth-retraction": .5, "mouth-elevation": .2},
    "v_EE": {"mouth-open": .16, "mouth-retraction": 1.2, "mouth-parling": 1.0, "mouth-corner-puller": .25}, "v_IH": {"mouth-open": .42, "mouth-retraction": .25, "mouth-parling": .5},
    "v_OH": {"mouth-open": .55, "mouth-pursing": .55, "mouth-protusion": .5}, "v_OO": {"mouth-open": .22, "mouth-pursing": .9, "mouth-protusion": .8},
    "v_MBP": {"mouth-compression": .8}, "v_FV": {"mouth-open": .10, "mouth-elevation": .55, "mouth-compression": .25}, "v_L": {"mouth-open": .36, "mouth-parling": .5},
    "v_S": {"mouth-open": .04, "mouth-parling": 1.0, "mouth-pursing": .22},
    "blink_L": {"eye-left-closure": 1.0}, "blink_R": {"eye-right-closure": 1.0}, "eyeWideLeft": {"eye-left-opened-up": .9}, "eyeWideRight": {"eye-right-opened-up": .9},
    "eyeSquintLeft": {"eye-left-slit": .8}, "eyeSquintRight": {"eye-right-slit": .8}, "browUpLeft": {"eyebrows-left-up": 1.0}, "browUpRight": {"eyebrows-right-up": 1.0},
    "browDownLeft": {"eyebrows-left-down": 1.0}, "browDownRight": {"eyebrows-right-down": 1.0},
    "wink_L": {"eye-left-closure": 1.0, "mouth-corner-puller": .25}, "wink_R": {"eye-right-closure": 1.0, "mouth-corner-puller": .25},
    "jawOpen": {"mouth-open": 1.0}, "smile": {"mouth-corner-puller": .8, "mouth-parling": .2}, "big_grin": {"mouth-corner-puller": 1.0, "mouth-open": .30, "mouth-parling": 1.0, **both("eye-%s-slit", .3)},
    "wacky_excited": {"mouth-corner-puller": .8, "mouth-open": .8, **both("eye-%s-opened-up", .9), **both("eyebrows-%s-up", .9)},
    "smirk": {"mouth-part-later": .0, "mouth-corner-puller": .45, "eyebrows-left-up": .6, "eye-right-slit": .3}, "shocked": {"mouth-open": .7, "mouth-pursing": .3, **both("eye-%s-opened-up", 1.0), **both("eyebrows-%s-up", 1.0)},
    "angry": {**both("eyebrows-%s-down", 1.0), **both("nose-%s-elevation", .4), **both("eye-%s-slit", .25), "mouth-compression": .4}, "frown": {"mouth-depression": .9, **both("eyebrows-%s-inner-up", .8)},
    "pout": {"mouth-pursing": .5, "mouth-protusion": 1.0, "mouth-depression": .3}, "chew": {"mouth-compression": .5, "mouth-open": .12, "mouth-protusion": .3},
    "mouthSmileLeft": {"mouth-corner-puller": .8}, "mouthSmileRight": {"mouth-corner-puller": .8},
}
SIDE = {"mouthSmileLeft": 1, "mouthSmileRight": -1}      # half-face shapes, cut down the middle


def shapes(V, ss):
    o = {}
    for k, d in SH.items():
        x = sum(w * u(n) for n, w in d.items() if w)
        if k in SIDE: x = x * ss(-.006, .006, V[:, 0] * SIDE[k])[:, None]
        if k == "smirk": x = x * (.25 + .75 * ss(-.012, .012, V[:, 0]))[:, None]
        o[k] = x
    return o

"""Face shapes from MakeHuman expression units (CC0): visemes, blinks, expressions."""
import numpy as np
from mh import target
U = "expression/units/caucasian/"
RAW = {}
def u(n):
    if n not in RAW: RAW[n] = target(U + n) * 1.05
    return RAW[n]
SH = {
    "v_AA": {"mouth-open": .85, "mouth-elevation": .25}, "v_AE": {"mouth-open": .55, "mouth-retraction": .5, "mouth-elevation": .25},
    "v_EE": {"mouth-open": .16, "mouth-retraction": 1.25, "mouth-parling": 1.0, "mouth-corner-puller": .25}, "v_IH": {"mouth-open": .42, "mouth-retraction": .25, "mouth-parling": .5},
    "v_OH": {"mouth-open": .55, "mouth-pursing": .55, "mouth-protusion": .5}, "v_OO": {"mouth-open": .22, "mouth-pursing": .9, "mouth-protusion": .8},
    "v_MBP": {"mouth-compression": .8}, "v_FV": {"mouth-open": .10, "mouth-elevation": .55, "mouth-compression": .25},
    "v_L": {"mouth-open": .36, "mouth-parling": .5, "tongue": 1}, "v_S": {"mouth-open": .04, "mouth-parling": 1.0, "mouth-pursing": .22},
    "blink_L": {"eye-left-closure": 1.0}, "blink_R": {"eye-right-closure": 1.0},
    "wide": {"eye-left-opened-up": .8, "eye-right-opened-up": .8, "eyebrows-left-up": .7, "eyebrows-right-up": .7},
    "sass_brow": {"eyebrows-left-up": 1.0, "eyebrows-right-down": .7, "eye-right-slit": .3},
    "smile": {"mouth-corner-puller": .8, "mouth-parling": .3}, "grin": {"mouth-corner-puller": .9, "mouth-open": .26, "mouth-parling": 1.0, "eye-left-slit": .25, "eye-right-slit": .25},
    "angry": {"eyebrows-left-down": 1.0, "eyebrows-right-down": 1.0, "nose-left-elevation": .4, "nose-right-elevation": .4},
    "pout": {"mouth-pursing": .5, "mouth-protusion": 1.0, "mouth-depression": .3},
}
def shapes(n):
    return {k: sum(w * u(x) for x, w in d.items() if x != "tongue") for k, d in SH.items()}

"""Face shapes from MakeHuman expression units (CC0): visemes, blinks, expressions."""
from mh import target

U = "expression/units/caucasian/"
RAW = {}


def u(n):
    if n not in RAW:
        RAW[n] = target(U + n) * 1.02
    return RAW[n]


SH = {
    "v_AA": {"mouth-open": 0.85, "mouth-elevation": 0.25},
    "v_OH": {"mouth-open": 0.55, "mouth-pursing": 0.55, "mouth-protusion": 0.5},
    "blink_L": {"eye-left-closure": 1.0},
    "blink_R": {"eye-right-closure": 1.0},
    "sass_brow": {"eyebrows-left-up": 1.0, "eyebrows-right-down": 0.6, "eye-right-slit": 0.25},
    "grin": {"mouth-corner-puller": 0.85, "mouth-open": 0.24, "mouth-parling": 0.9},
    "pout": {"mouth-pursing": 0.5, "mouth-protusion": 0.9},
}


def shapes(n):
    return {k: sum(w * u(x) for x, w in d.items()) for k, d in SH.items()}

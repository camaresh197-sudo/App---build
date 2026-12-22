"""Face shapes from MakeHuman expression units (CC0) for goofy adult dancer."""
from mh import target

U = "expression/units/caucasian/"
RAW = {}


def u(n):
    if n not in RAW:
        RAW[n] = target(U + n) * 0.92
    return RAW[n]


SH = {
    "v_AA": {"mouth-open": 0.70, "mouth-elevation": 0.20},
    "v_OH": {"mouth-open": 0.48, "mouth-pursing": 0.55, "mouth-protusion": 0.45},
    "blink_L": {"eye-left-closure": 1.0},
    "blink_R": {"eye-right-closure": 1.0},
    "wide": {"eye-left-opened-up": 0.65, "eye-right-opened-up": 0.65, "eyebrows-left-up": 0.6, "eyebrows-right-up": 0.6},
    "grin": {"mouth-corner-puller": 0.55, "mouth-open": 0.22, "mouth-parling": 0.55},
    "derp": {"eyebrows-left-up": 0.9, "eyebrows-right-down": 0.6, "mouth-pursing": 0.35},
}


def shapes(n):
    return {k: sum(w * u(x) for x, w in d.items()) for k, d in SH.items()}

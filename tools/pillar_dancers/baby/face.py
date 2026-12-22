"""Face shapes from MakeHuman expression units (CC0) for 1-year-old breakdance prodigy."""
from mh import target

U = "expression/units/caucasian/"
RAW = {}


def u(n):
    if n not in RAW:
        RAW[n] = target(U + n) * 0.90
    return RAW[n]


SH = {
    "v_AA": {"mouth-open": 0.65, "mouth-elevation": 0.18},
    "v_OH": {"mouth-open": 0.45, "mouth-pursing": 0.55, "mouth-protusion": 0.42},
    "blink_L": {"eye-left-closure": 1.0},
    "blink_R": {"eye-right-closure": 1.0},
    "smirk": {"mouth-corner-puller": 0.72, "eyebrows-left-up": 0.85, "eyebrows-right-down": 0.35},
    "hype": {"mouth-open": 0.55, "mouth-corner-puller": 0.80, "eye-left-opened-up": 0.70, "eye-right-opened-up": 0.70, "eyebrows-left-up": 0.70, "eyebrows-right-up": 0.70},
    "focus": {"eyebrows-left-down": 0.55, "eyebrows-right-down": 0.55, "mouth-pursing": 0.32},
}


def shapes(n):
    return {k: sum(w * u(x) for x, w in d.items()) for k, d in SH.items()}

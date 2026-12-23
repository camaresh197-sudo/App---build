"""Face expression shape keys from MakeHuman expression units (CC0) for Bald Sniper Dad."""
from mh import target

U = "expression/units/caucasian/"
RAW = {}


def u(n):
    if n not in RAW:
        RAW[n] = target(U + n) * 0.92
    return RAW[n]


SH = {
    "v_AA": {"mouth-open": 0.68, "mouth-elevation": 0.18},
    "v_OH": {"mouth-open": 0.45, "mouth-pursing": 0.52, "mouth-protusion": 0.40},
    "blink_L": {"eye-left-closure": 1.0},
    "blink_R": {"eye-right-closure": 1.0},
    "wide": {"eye-left-opened-up": 0.75, "eye-right-opened-up": 0.75, "eyebrows-left-up": 0.55, "eyebrows-right-up": 0.55},
    "manic": {"mouth-corner-puller": 0.65, "mouth-open": 0.25, "mouth-parling": 0.60, "eye-right-opened-up": 0.60},
    "twitch": {"eyebrows-left-up": 0.95, "eyebrows-right-down": 0.70, "eye-left-closure": 0.35},
}


def shapes(n):
    return {k: sum(w * u(x) for x, w in d.items()) for k, d in SH.items()}

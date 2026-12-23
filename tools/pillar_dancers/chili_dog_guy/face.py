"""Full facial expression & lip-sync blendshapes (34 shape keys) from MakeHuman CC0 expression units
+ asymmetrical left/right spatial splits + midline symmetry seam healing (fixes MakeHuman raw x==0 zero-delta brow/nose creases!)."""
import numpy as np
from mh import target

U = "expression/units/caucasian/"
RAW = {}


def u(n):
    if n not in RAW:
        RAW[n] = target(U + n) * 1.05
    return RAW[n]


def side_mask(V, side, w=0.014):
    """Smooth left (+X, side=+1) or right (-X, side=-1) facial split mask for asymmetric L/R blendshapes."""
    t = np.clip(0.5 + side * V[:, 0] / (2.0 * w), 0.0, 1.0)
    return (t * t * (3.0 - 2.0 * t))[:, None]


def heal_midline(V_ref, delta):
    """MakeHuman left/right expression targets (like eyebrows-left-down + eyebrows-right-down) often leave
    x==0 midline vertices at zero displacement while their immediate +-X neighbors move, causing a sharp
    vertical pinch right down the glabella/nose/chin. Fill any frozen midline vertex from its nearest +-X neighbors!"""
    d = delta.copy()
    mid = np.nonzero((np.abs(V_ref[:, 0]) < 1e-4) & (V_ref[:, 1] < 0.02))[0]
    if len(mid) == 0:
        return d
    off = np.nonzero((np.abs(V_ref[:, 0]) >= 5e-4) & (np.abs(V_ref[:, 0]) < 0.015) & (V_ref[:, 1] < 0.02))[0]
    if len(off) == 0:
        return d
    P_off = V_ref[off]
    for vi in mid:
        if np.linalg.norm(d[vi]) > 3e-4:
            continue
        p = V_ref[vi]
        dist2 = np.sum((P_off - p) ** 2, axis=1)
        near = off[dist2 < 0.008 ** 2]
        if len(near) >= 2:
            avg = d[near].mean(axis=0)
            if np.linalg.norm(avg) > 4e-4:
                d[vi] = avg
    return d


# Core symmetric & native L/R expression recipes (all units verified against MPFB2 HM08 CC0!)
SH = {
    # --- 10 Full Lip-Sync Visemes (matching Mama/Jeff/Hero lipsync pipeline) ---
    "v_AA": {"mouth-open": 0.88, "mouth-elevation": 0.24},
    "v_AE": {"mouth-open": 0.56, "mouth-retraction": 0.52, "mouth-elevation": 0.24},
    "v_EE": {"mouth-open": 0.20, "mouth-retraction": 0.82, "mouth-parling": 1.00},
    "v_IH": {"mouth-open": 0.26, "mouth-retraction": 0.34, "mouth-parling": 0.45},
    "v_OH": {"mouth-open": 0.58, "mouth-pursing": 0.58, "mouth-protusion": 0.52},
    "v_OO": {"mouth-open": 0.24, "mouth-pursing": 0.92, "mouth-protusion": 0.82},
    "v_MBP": {"mouth-compression": 0.85},
    "v_FV": {"mouth-open": 0.10, "mouth-elevation": 0.55, "mouth-compression": 0.25},
    "v_L": {"mouth-open": 0.38, "mouth-parling": 0.55},
    "v_S": {"mouth-open": 0.08, "mouth-parling": 1.00, "mouth-retraction": 0.38},

    # --- 12 Eye & Brow FACS Controls ---
    "blink_L": {"eye-left-closure": 1.00},
    "blink_R": {"eye-right-closure": 1.00},
    "eyeWideLeft": {"eye-left-opened-up": 0.90},
    "eyeWideRight": {"eye-right-opened-up": 0.90},
    "eyeSquintLeft": {"eye-left-slit": 0.85},
    "eyeSquintRight": {"eye-right-slit": 0.85},
    "browUpLeft": {"eyebrows-left-up": 1.00},
    "browUpRight": {"eyebrows-right-up": 1.00},
    "browDownLeft": {"eyebrows-left-down": 1.00},
    "browDownRight": {"eyebrows-right-down": 1.00},
    "wink_L": {"eye-left-closure": 1.00, "mouth-corner-puller": 0.45, "eyebrows-right-up": 0.55},
    "wink_R": {"eye-right-closure": 1.00, "mouth-corner-puller": 0.45, "eyebrows-left-up": 0.55},

    # --- 10 Rich Character Acting Expressions ---
    "jawOpen": {"mouth-open": 1.00},
    "smile": {"mouth-corner-puller": 0.82, "mouth-parling": 0.30, "eye-left-slit": 0.20, "eye-right-slit": 0.20},
    "big_grin": {"mouth-corner-puller": 0.95, "mouth-open": 0.36, "mouth-parling": 0.95, "eye-left-slit": 0.32, "eye-right-slit": 0.32, "eyebrows-left-up": 0.35, "eyebrows-right-up": 0.35},
    "wacky_excited": {"mouth-corner-puller": 0.90, "mouth-open": 0.58, "mouth-parling": 0.82, "eye-left-opened-up": 0.72, "eye-right-opened-up": 0.72, "eyebrows-left-up": 0.88, "eyebrows-right-up": 0.88},
    "smirk": {"eyebrows-left-up": 0.92, "eyebrows-right-down": 0.42, "eye-right-slit": 0.28, "mouth-corner-puller": 0.62},
    "shocked": {"mouth-open": 0.88, "mouth-pursing": 0.32, "eye-left-opened-up": 0.95, "eye-right-opened-up": 0.95, "eyebrows-left-up": 0.95, "eyebrows-right-up": 0.95},
    "angry": {"eyebrows-left-down": 0.95, "eyebrows-right-down": 0.95, "eye-left-slit": 0.45, "eye-right-slit": 0.45, "nose-left-elevation": 0.60, "nose-right-elevation": 0.60, "mouth-depression": 0.60, "mouth-compression": 0.42},
    "frown": {"mouth-depression": 0.88, "eyebrows-left-down": 0.45, "eyebrows-right-down": 0.45},
    "pout": {"mouth-pursing": 0.65, "mouth-protusion": 0.95, "mouth-depression": 0.35},
    "chew": {"mouth-open": 0.32, "mouth-compression": 0.55, "mouth-pursing": 0.42, "mouth-elevation": 0.30, "eye-left-slit": 0.25, "eye-right-slit": 0.25},
}


def shapes(V_ref):
    out = {k: heal_midline(V_ref, sum(w * u(x) for x, w in d.items())) for k, d in SH.items()}
    sm = u("mouth-corner-puller")
    out["mouthSmileLeft"] = sm * side_mask(V_ref, 1.0)
    out["mouthSmileRight"] = sm * side_mask(V_ref, -1.0)
    out["smirk"] = heal_midline(
        V_ref,
        out["smirk"] * 0.5
        + (u("mouth-corner-puller") * 0.82 * side_mask(V_ref, 1.0))
        + (u("eyebrows-left-up") * 0.68 + u("eyebrows-right-down") * 0.35) * 0.5,
    )
    return out

"""Full facial expression & lip-sync blendshapes (34 shape keys) from MakeHuman CC0 expression units
+ asymmetrical left/right spatial splits for Jeff/Patrick/Hero-grade facial acting and lip-sync."""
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
    "big_grin": {"mouth-corner-puller": 1.00, "mouth-open": 0.38, "mouth-parling": 1.00, "eye-left-slit": 0.32, "eye-right-slit": 0.32, "eyebrows-left-up": 0.35, "eyebrows-right-up": 0.35},
    "wacky_excited": {"mouth-corner-puller": 0.95, "mouth-open": 0.62, "mouth-parling": 0.85, "eye-left-opened-up": 0.78, "eye-right-opened-up": 0.78, "eyebrows-left-up": 0.90, "eyebrows-right-up": 0.90},
    "smirk": {"eyebrows-left-up": 0.95, "eyebrows-right-down": 0.45, "eye-right-slit": 0.30, "mouth-corner-puller": 0.65},
    "shocked": {"mouth-open": 0.92, "mouth-pursing": 0.35, "eye-left-opened-up": 1.00, "eye-right-opened-up": 1.00, "eyebrows-left-up": 1.00, "eyebrows-right-up": 1.00},
    "angry": {"eyebrows-left-down": 1.00, "eyebrows-right-down": 1.00, "eye-left-slit": 0.45, "eye-right-slit": 0.45, "nose-left-elevation": 0.65, "nose-right-elevation": 0.65, "mouth-depression": 0.65, "mouth-compression": 0.45},
    "frown": {"mouth-depression": 0.90, "eyebrows-left-down": 0.45, "eyebrows-right-down": 0.45},
    "pout": {"mouth-pursing": 0.65, "mouth-protusion": 1.00, "mouth-depression": 0.35},
    "chew": {"mouth-open": 0.32, "mouth-compression": 0.55, "mouth-pursing": 0.42, "mouth-elevation": 0.30, "eye-left-slit": 0.25, "eye-right-slit": 0.25},
}


def heal_midline(V_ref, delta):
    """Fill MakeHuman x==0 midline vertices left frozen/discontinuous on asymmetric L/R expression units."""
    out = delta.copy()
    ax = np.abs(V_ref[:, 0])
    mid = np.nonzero((ax < 1e-4) & (V_ref[:, 1] < 0.05))[0]
    nbr = np.nonzero((ax >= 5e-4) & (ax < 0.015) & (V_ref[:, 1] < 0.05))[0]
    if len(mid) == 0 or len(nbr) == 0:
        return out
    Pm, Pn = V_ref[mid], V_ref[nbr]
    Dn = delta[nbr]
    for k, vi in enumerate(mid):
        d2 = np.sum((Pn - Pm[k]) ** 2, axis=1)
        close = d2 < (0.008 ** 2)
        if not np.any(close):
            continue
        inv = 1.0 / np.maximum(np.sqrt(d2[close]), 1e-5)
        avg = (Dn[close] * inv[:, None]).sum(axis=0) / inv.sum()
        # Heal frozen midline pins or sharp midline discontinuities
        if np.linalg.norm(out[vi] - avg) > 0.0004 and np.linalg.norm(avg) > 0.0002:
            out[vi] = np.array([0.0, avg[1], avg[2]])
    return out


def shapes(V_ref):
    out = {k: sum(w * u(x) for x, w in d.items()) for k, d in SH.items()}
    for k, d in SH.items():      # his resting smile already pulls the corners; an open mouth lets go of them, or the cheeks fold over
        out[k] = out[k] - 0.85 * d.get("mouth-open", 0) * u("mouth-corner-puller")
    # Add asymmetric left/right smile & sneer keys using spatial side mask!
    sm = u("mouth-corner-puller")
    out["mouthSmileLeft"] = sm * side_mask(V_ref, 1.0)
    out["mouthSmileRight"] = sm * side_mask(V_ref, -1.0)
    # Asymmetric smirk bias on left corner (+X)
    out["smirk"] = out["smirk"] * 0.5 + (u("mouth-corner-puller") * 0.85 * side_mask(V_ref, 1.0)) + (u("eyebrows-left-up") * 0.70 + u("eyebrows-right-down") * 0.35) * 0.5
    # Progressive cheek puff + lower jaw/double-chin fullness as Jake eats chili dogs all song
    z_max = float(V_ref[:, 2].max())
    y_min = float(V_ref[:, 1].min())
    dx = np.abs(V_ref[:, 0])
    dz_cheek = V_ref[:, 2] - (z_max - 0.145)
    dy_front = V_ref[:, 1] - (y_min + 0.055)
    cheek_m = np.exp(-((dx - 0.048) / 0.036) ** 2) * np.exp(-(dz_cheek / 0.042) ** 2) * np.clip((0.09 - dy_front) / 0.07, 0.0, 1.0)
    chin_m = np.exp(-(dx / 0.065) ** 2) * np.exp(-((V_ref[:, 2] - (z_max - 0.215)) / 0.035) ** 2) * np.clip((0.08 - dy_front) / 0.06, 0.0, 1.0)
    fat_d = np.zeros_like(V_ref)
    fat_d[:, 0] = np.sign(V_ref[:, 0]) * (0.022 * cheek_m + 0.012 * chin_m)
    fat_d[:, 1] = -0.014 * cheek_m - 0.012 * chin_m
    fat_d[:, 2] = -0.004 * cheek_m - 0.016 * chin_m
    out["fat_face"] = fat_d
    return {k: heal_midline(V_ref, d) for k, d in out.items()}

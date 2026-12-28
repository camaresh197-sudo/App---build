"""Where his hair and beard grow, shared by the modeller (Blender) and the painter (system Python). Metres, he faces -Y, L = landmarks."""
import numpy as np
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / np.where(np.abs(np.asarray(b, float) - a) < 1e-9, 1e-9, np.asarray(b, float) - a), 0, 1))


def az(P, L):
    """degrees round the head: 0 nose, 90 ear, 180 nape"""
    return np.degrees(np.arctan2(np.abs(P[..., 0]), -(P[..., 1] - L["ear"][1] + .010)))


def scalp_low(a):                                    # lowest hair above the eye line
    return np.interp(a, [0, 25, 42, 52, 60, 72, 84, 96, 108, 125, 150, 180], [.066, .064, .056, .040, .016, -.012, .006, .022, .004, -.034, -.056, -.060])


def scalp(P, L, soft=.004):
    e = P[..., 2] - L["eye"][2]; a = az(P, L); return ss(-soft, soft, e - scalp_low(a))


def beard(P, L):
    """0..1 beard density"""
    m = L["mouth"]; x, y = np.abs(P[..., 0]), P[..., 1]; z = P[..., 2] - m[2]; a = az(P, L)
    up = np.interp(a, [0, 4, 9, 13, 17, 24, 34, 48, 60, 70, 78, 84], [.0195, .0190, .0165, .0110, .0040, -.0030, -.0010, .0110, .0250, .042, .060, .062]); lo = np.interp(a, [0, 20, 40, 60, 75, 86], [-.064, -.062, -.052, -.034, -.014, .010])
    d = ss(.0075, -.0055, z - up) * ss(-.007, .003, z - lo) * ss(88, 80, a)
    lips = 1 - ss(.92, 1.10, np.sqrt((x / .0300) ** 2 + ((z + .0015) / np.where(z > -.0015, .0046, .0100)) ** 2)) * 1.0           # clear of the lips
    soul = 1 - .30 * np.exp(-((x - .0125) / .0055) ** 2 - ((z + .0165) / .005) ** 2)                                  # thinner beside the soul patch
    phil = 1 - .12 * np.exp(-(x / .0028) ** 2) * ss(.004, .010, z)
    under = ss(m[1] + .125, m[1] + .080, y) + (z > -.03) * ss(82, 76, a)
    return np.clip(d * (1 - lips) * soul * phil * np.clip(under, 0, 1), 0, 1)


def brow(P, L):
    """distance across the brow (-1..1) and along it (0 inner .. 1 tail)"""
    e = L["eye"]; x = np.abs(P[..., 0]) - e[0]; t = (x + .0215) / .046; c = np.interp(t, [0, .25, .6, .8, 1], [.0150, .0170, .0195, .0190, .0140]); h = np.interp(t, [-.05, .02, .15, .5, .8, 1.02], [.0018, .0044, .0054, .0050, .0036, .0008]); return (P[..., 2] - e[2] - c) / h, t

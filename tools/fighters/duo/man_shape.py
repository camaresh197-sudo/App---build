"""His body: MakeHuman base (CC0) pulled to the user's sheets - an average-build man of about 28, 1.80 m with hair, broad calm face, straight nose, soft full jaw."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pillar_dancers", "mama"))
import mh
from mh import target
U = "macrodetails/universal-male-%s-%smuscle-%sweight"
def two(n, w): return [("eyes/l-" + n, w), ("eyes/r-" + n, w)]
def cheek(n, w): return [("cheek/l-" + n, w), ("cheek/r-" + n, w)]
RECIPE = [("macrodetails/caucasian-male-young", 1.0), (U % ("young", "average", "average"), .62), (U % ("young", "max", "average"), .12), (U % ("young", "average", "min"), .26)]      # the head's likeness comes from fit.py
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
HEAD = 1.115                                          # the sheets give him 6.7 heads with the hair


def shaped(V):
    V = V.copy()
    for n, w in RECIPE: V += w * target(n, len(V))
    return V


class Warp:
    """the head: scaled about the neck, then fit.py's smooth warp (space) and last corrections (per vertex) onto the points traced from the user's picture"""
    def __init__(s, S, F, G, fit=True):
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "man_fit.npz"); d = np.load(p) if fit and os.path.exists(p) else None; s.fit = [(d["c%d" % i], d["w%d" % i]) for i in range(int(d["n"]))] if d is not None else []; s.local = d["R"] if d is not None else None; s.ball = d["ball"] if d is not None else None
        c = lambda g: S[np.unique(F[G == g])].mean(0); s.neck = c("joint-neck"); s.eye = c("helper-l-eye"); t = np.vstack([S[np.unique(F[G == "helper-upper-teeth"])], S[np.unique(F[G == "helper-lower-teeth"])]]); b = np.unique(F[G == "body"]); B = S[b]; f = B[(np.abs(B[:, 0]) < .012) & (B[:, 2] > s.eye[2] - .06) & (B[:, 2] < s.eye[2])]; s.nose = f[f[:, 1].argmin()]; s.mouth = np.array([0, s.nose[1] + .012, t[:, 2].mean()]); f = B[(np.abs(B[:, 0]) < .01) & (B[:, 2] < s.mouth[2] - .02) & (B[:, 2] > s.mouth[2] - .09) & (B[:, 1] < s.nose[1] + .035)]; s.chin = f[f[:, 2].argmin()]
    def __call__(s, P):
        P = np.array(P, float); k = ss(s.neck[2] + .005, s.neck[2] + .085, P[:, 2] + .050 * ss(-.060, -.115, P[:, 1]))[:, None]; P = P + k * (P - s.neck - [0, .0, .02]) * (HEAD - 1); far = ss(1.42, 1.50, P[:, 2])[:, None]
        for c, w in s.fit:
            q = np.empty_like(P)
            for i in range(0, len(P), 4000): p = P[i:i + 4000]; q[i:i + 4000] = kernel(p, c) @ w[:len(c)] + w[len(c)] + p @ w[len(c) + 1:]
            P = P + q * far
        return P
    def shape(s, P): return s(P) + s.local                        # the resting head; face shapes are differences of s() and so ride along


def kernel(P, c): return np.sqrt(((P[:, None] - c[None]) ** 2).sum(2) + .022 ** 2)

"""Mama's body shape: an adult (about 30) woman, heavily pregnant, wide hips, full lips, big eyes."""
import numpy as np
from mh import target
U = "macrodetails/universal-female-%s-%smuscle-%sweight"
RECIPE = [
    ("macrodetails/caucasian-female-young", 0.86), ("macrodetails/caucasian-female-old", 0.14),
    (U % ("young", "average", "average"), 0.55), (U % ("young", "average", "max"), 0.31), (U % ("old", "average", "average"), 0.14),
    ("breast/female-young-averagemuscle-averageweight-maxcup-averagefirmness", 0.8),
    ("stomach/stomach-pregnant-incr", 1.0), ("stomach/stomach-navel-out", 0.7),
    ("buttocks/buttocks-volume-incr", 0.85), ("hip/hip-scale-horiz-incr", 0.55), ("hip/hip-scale-depth-incr", 0.25),
    ("torso/measure-shoulder-dist-decr", 0.35), ("torso/measure-hips-circ-incr", 0.35),
    # face
    ("mouth/mouth-upperlip-volume-incr", 0.9), ("mouth/mouth-lowerlip-volume-incr", 0.9),
    ("mouth/mouth-upperlip-height-incr", 0.75), ("mouth/mouth-lowerlip-height-incr", 0.7), ("mouth/mouth-cupidsbow-incr", 0.6),
    ("mouth/mouth-scale-horiz-incr", 0.35), ("mouth/mouth-angles-up", 0.25),
    ("nose/nose-scale-horiz-decr", 0.45), ("nose/nose-volume-decr", 0.35), ("nose/nose-point-up", 0.35),
    ("eyes/l-eye-scale-incr", 0.75), ("eyes/r-eye-scale-incr", 0.75), ("eyes/l-eye-corner1-up", 0.4), ("eyes/r-eye-corner1-up", 0.4),
    ("eyes/l-eye-height2-incr", 0.35), ("eyes/r-eye-height2-incr", 0.35),
    ("cheek/l-cheek-bones-incr", 0.5), ("cheek/r-cheek-bones-incr", 0.5), ("cheek/l-cheek-volume-incr", 0.25), ("cheek/r-cheek-volume-incr", 0.25),
    ("eyebrows/eyebrows-angle-up", 0.4),
]


def shaped(V):
    V = V.copy()
    for n, w in RECIPE:
        V += w * target(n, len(V))
    return V

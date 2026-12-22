"""Hybrid body shape: 22yo ultra-slim flamboyant glam twink child of Jeff & living Patrick.
Lean waist, narrow shoulders, defined cheekbones, pointed ears, full expressive lips, big eyes."""
from mh import target

RECIPE = [
    ("macrodetails/caucasian-male-young", 1.0),
    ("macrodetails/universal-male-young-minmuscle-minweight", 0.85),
    ("macrodetails/universal-male-young-minmuscle-averageweight", 0.15),
    ("macrodetails/proportions/male-young-minmuscle-minweight-idealproportions", 0.65),
    # ultra-slim twink torso & hips
    ("torso/measure-shoulder-dist-decr", 0.35),
    ("torso/measure-waist-circ-decr", 0.55),
    ("buttocks/buttocks-volume-incr", 0.35),
    # glam chiseled face + Jeff cheekbones/chin + Patrick big eyes
    ("head/head-invertedtriangular", 0.45),
    ("head/head-fat-decr", 0.50),
    ("chin/chin-triangle", 0.45),
    ("chin/chin-width-decr", 0.35),
    ("cheek/l-cheek-bones-incr", 0.65),
    ("cheek/r-cheek-bones-incr", 0.65),
    # pointed sea-creature / starfish ears
    ("ears/l-ear-shape-pointed", 1.0),
    ("ears/r-ear-shape-pointed", 1.0),
    ("ears/l-ear-scale-incr", 0.75),
    ("ears/r-ear-scale-incr", 0.75),
    ("ears/l-ear-wing-incr", 0.70),
    ("ears/r-ear-wing-incr", 0.70),
    # expressive glam lips & cheeky smile
    ("mouth/mouth-upperlip-volume-incr", 0.55),
    ("mouth/mouth-lowerlip-volume-incr", 0.65),
    ("mouth/mouth-cupidsbow-incr", 0.55),
    ("mouth/mouth-angles-up", 0.55),
    ("mouth/mouth-scale-horiz-incr", 0.25),
    # big eyes & sharp arched brows
    ("eyes/l-eye-scale-incr", 0.60),
    ("eyes/r-eye-scale-incr", 0.60),
    ("eyes/l-eye-corner1-up", 0.45),
    ("eyes/r-eye-corner1-up", 0.45),
    ("eyebrows/eyebrows-angle-up", 0.65),
    ("nose/nose-scale-horiz-decr", 0.35),
    ("nose/nose-point-up", 0.25),
    # subtle resting cheeky grin so teeth/buck-tooth hint peeks naturally
    ("expression/units/caucasian/mouth-corner-puller", 0.50),
    ("expression/units/caucasian/mouth-parling", 0.38),
    ("expression/units/caucasian/mouth-open", 0.10),
]


def shaped(V):
    V = V.copy()
    for n, w in RECIPE:
        V += w * target(n, len(V))
    return V

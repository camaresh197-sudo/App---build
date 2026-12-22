"""Goofy adult dancer body shape: short (~1.44m), super skinny wiry 38yo adult, gaunt cheeks,
huge dumbo ears, big goofy nose, wide bulging asymmetrical eyes, huge open buck-tooth grin."""
from mh import target

RECIPE = [
    ("macrodetails/caucasian-male-young", 0.58),
    ("macrodetails/caucasian-male-old", 0.42),
    ("macrodetails/universal-male-young-minmuscle-minweight", 0.60),
    ("macrodetails/universal-male-old-minmuscle-minweight", 0.40),
    # narrow scrawny frame
    ("torso/measure-shoulder-dist-decr", 0.55),
    ("torso/measure-waist-circ-decr", 0.50),
    # gaunt adult face with prominent features
    ("head/head-fat-decr", 0.90),
    ("head/head-age-incr", 0.50),
    ("cheek/l-cheek-volume-decr", 0.85),
    ("cheek/r-cheek-volume-decr", 0.85),
    # big protruding dumbo ears
    ("ears/l-ear-scale-incr", 1.00),
    ("ears/r-ear-scale-incr", 1.00),
    ("ears/l-ear-flap-incr", 1.00),
    ("ears/r-ear-flap-incr", 1.00),
    # big goofy nose & asymmetrical wide eyes
    ("eyes/l-eye-scale-incr", 1.00),
    ("eyes/r-eye-scale-incr", 0.82),
    ("nose/nose-volume-incr", 0.70),
    ("nose/nose-scale-vert-incr", 0.35),
    ("nose/nose-point-down", 0.25),
    # huge goofy grin with open mouth (so crooked teeth & drool read cleanly!)
    ("mouth/mouth-scale-horiz-incr", 0.85),
    ("mouth/mouth-angles-up", 0.90),
    ("chin/chin-width-decr", 0.45),
    ("chin/chin-height-incr", 0.20),
    ("expression/units/caucasian/mouth-open", 0.32),
    ("expression/units/caucasian/mouth-corner-puller", 0.85),
    ("expression/units/caucasian/mouth-parling", 0.75),
    ("expression/units/caucasian/eye-left-opened-up", 0.95),
    ("expression/units/caucasian/eye-right-opened-up", 0.65),
    ("expression/units/caucasian/eyebrows-left-up", 0.85),
    ("expression/units/caucasian/eyebrows-right-up", 0.40),
]


def shaped(V):
    V = V.copy()
    for n, w in RECIPE:
        V += w * target(n, len(V))
    return V

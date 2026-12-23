"""Wacky Chili Dog Guy body & face morphs on MakeHuman HM08:
lean-average charmingly scruffy ~30yo guy (~1.78m), defined jawline & cheekbones,
expressive eyes, charismatic asymmetrical smirk, and relaxed casual adult build."""
from mh import target

RECIPE = [
    ("macrodetails/caucasian-male-young", 0.88),
    ("macrodetails/caucasian-male-old", 0.12),
    ("macrodetails/universal-male-young-averagemuscle-averageweight", 0.72),
    ("macrodetails/universal-male-young-minmuscle-averageweight", 0.28),
    ("macrodetails/proportions/male-young-averagemuscle-averageweight-idealproportions", 0.45),
    # Lean casual adult proportions (fits layered tee + flannel + thin fur coat cleanly!)
    ("torso/measure-waist-circ-decr", 0.18),
    ("torso/measure-shoulder-dist-incr", 0.12),
    # Expressive, charming stylized face matching the 2D concept art
    ("head/head-fat-decr", 0.45),
    ("neck/neck-scale-horiz-decr", 0.14),
    ("cheek/l-cheek-bones-incr", 0.42),
    ("cheek/r-cheek-bones-incr", 0.42),
    ("chin/chin-width-decr", 0.22),
    ("chin/chin-height-incr", 0.12),
    # Expressive warm eyes & friendly charismatic nose
    ("eyes/l-eye-scale-incr", 0.62),
    ("eyes/r-eye-scale-incr", 0.62),
    ("nose/nose-volume-incr", 0.16),
    ("nose/nose-scale-vert-incr", 0.10),
    # Subtle relaxed closed mischievous smirk in rest pose (all 34 blendshapes deform cleanly from neutral!)
    ("mouth/mouth-scale-horiz-incr", 0.28),
    ("mouth/mouth-angles-up", 0.40),
    ("expression/units/caucasian/mouth-corner-puller", 0.30),
    ("expression/units/caucasian/eyebrows-left-up", 0.24),
]


def shaped(V):
    V = V.copy()
    for n, w in RECIPE:
        V += w * target(n, len(V))
    return V

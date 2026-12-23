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
    ("head/head-fat-decr", 0.35),
    ("cheek/l-cheek-bones-incr", 0.38),
    ("cheek/r-cheek-bones-incr", 0.38),
    ("chin/chin-width-decr", 0.12),
    ("chin/chin-height-incr", 0.15),
    # Expressive warm eyes & friendly charismatic nose
    ("eyes/l-eye-scale-incr", 0.55),
    ("eyes/r-eye-scale-incr", 0.55),
    ("nose/nose-volume-incr", 0.18),
    ("nose/nose-scale-vert-incr", 0.12),
    # Subtle relaxed closed mischievous smirk in rest pose (so all 34 blendshapes deform cleanly from neutral!)
    ("mouth/mouth-scale-horiz-incr", 0.22),
    ("mouth/mouth-angles-up", 0.35),
    ("expression/units/caucasian/mouth-corner-puller", 0.25),
    ("expression/units/caucasian/eyebrows-left-up", 0.18),
]


def shaped(V):
    V = V.copy()
    for n, w in RECIPE:
        V += w * target(n, len(V))
    return V

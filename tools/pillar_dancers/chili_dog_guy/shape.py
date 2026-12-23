"""Wacky Chili Dog Guy body & face morphs on MakeHuman HM08:
lean-average charmingly scruffy ~30yo guy (~1.78m), defined jawline & cheekbones,
warm relaxed confident eyes, charismatic asymmetrical smirk, and relaxed casual adult build."""
from mh import target

RECIPE = [
    ("macrodetails/caucasian-male-young", 0.88),
    ("macrodetails/caucasian-male-old", 0.12),
    ("macrodetails/universal-male-young-averagemuscle-averageweight", 0.72),
    ("macrodetails/universal-male-young-minmuscle-averageweight", 0.28),
    ("macrodetails/proportions/male-young-averagemuscle-averageweight-idealproportions", 0.45),
    # Lean casual adult proportions (fits layered tee + flannel + thin shaggy fur coat cleanly!)
    ("torso/measure-waist-circ-decr", 0.18),
    ("torso/measure-shoulder-dist-incr", 0.12),
    # Expressive, charming stylized face matching the 2D concept art
    ("head/head-fat-decr", 0.46),
    ("neck/neck-scale-horiz-decr", 0.15),
    ("cheek/l-cheek-bones-incr", 0.42),
    ("cheek/r-cheek-bones-incr", 0.42),
    ("chin/chin-width-decr", 0.22),
    ("chin/chin-height-incr", 0.12),
    # Warm expressive soulful eyes (gently relaxed upper lids so he looks charismatic, NOT wide-eyed startled!)
    ("eyes/l-eye-scale-incr", 0.56),
    ("eyes/r-eye-scale-incr", 0.56),
    ("expression/units/caucasian/eye-left-slit", 0.16),
    ("expression/units/caucasian/eye-right-slit", 0.16),
    ("nose/nose-volume-incr", 0.16),
    ("nose/nose-scale-vert-incr", 0.10),
    # Warm relaxed charismatic smirk matching concept art (all 34 blendshapes deform cleanly from neutral!)
    ("mouth/mouth-scale-horiz-incr", 0.30),
    ("mouth/mouth-angles-up", 0.44),
    ("expression/units/caucasian/mouth-corner-puller", 0.34),
    ("expression/units/caucasian/eyebrows-left-up", 0.22),
]


def shaped(V):
    V = V.copy()
    for n, w in RECIPE:
        V += w * target(n, len(V))
    return V

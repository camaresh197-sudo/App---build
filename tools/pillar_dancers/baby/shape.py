"""1-year-old child prodigy toddler body shape on MakeHuman HM08:
smooth Pixar-cute 1yo toddler proportions, soft chubby cheeks, button nose,
big confident dark eyes, and adorable 2-tooth prodigy smirk."""
from mh import target

RECIPE = [
    ("macrodetails/caucasian-male-baby", 0.85),
    ("macrodetails/caucasian-male-child", 0.15),
    ("macrodetails/universal-male-baby-averagemuscle-averageweight", 0.65),
    ("macrodetails/universal-male-baby-minmuscle-maxweight", 0.35),
    # Smooth adorable round 1-year-old baby head & soft rosy cheeks (avoid pinched jowl creases!)
    ("head/head-round", 0.55),
    ("head/head-fat-incr", 0.22),
    ("cheek/l-cheek-volume-incr", 0.45),
    ("cheek/r-cheek-volume-incr", 0.45),
    # Big sparkling expressive baby eyes + cute tiny button nose
    ("eyes/l-eye-scale-incr", 1.00),
    ("eyes/r-eye-scale-incr", 1.00),
    ("nose/nose-scale-vert-decr", 0.40),
    ("nose/nose-point-up", 0.32),
    ("nose/nose-volume-decr", 0.25),
    # Cute confident little prodigy smirk showing tiny front baby teeth + one cocky raised eyebrow!
    ("mouth/mouth-angles-up", 0.48),
    ("expression/units/caucasian/mouth-corner-puller", 0.40),
    ("expression/units/caucasian/mouth-open", 0.09),
    ("expression/units/caucasian/mouth-parling", 0.24),
    ("expression/units/caucasian/eyebrows-left-up", 0.55),
    ("expression/units/caucasian/eye-left-opened-up", 0.35),
    ("expression/units/caucasian/eye-right-opened-up", 0.25),
]


def shaped(V):
    V = V.copy()
    for n, w in RECIPE:
        V += w * target(n, len(V))
    return V

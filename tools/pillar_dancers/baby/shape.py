"""1-year-old child prodigy toddler body shape on MakeHuman HM08:
unmistakably 1yo chubby toddler proportions, big round baby head, chubby rosy cheeks,
cute button nose, big confident dark eyes, and cocky 2-tooth prodigy smirk."""
from mh import target

RECIPE = [
    ("macrodetails/caucasian-male-baby", 0.88),
    ("macrodetails/caucasian-male-child", 0.12),
    ("macrodetails/universal-male-baby-minmuscle-maxweight", 0.68),
    ("macrodetails/universal-male-baby-averagemuscle-averageweight", 0.32),
    # Adorable round chubby 1-year-old baby head & cheeks
    ("head/head-round", 0.65),
    ("head/head-fat-incr", 0.55),
    ("cheek/l-cheek-volume-incr", 0.85),
    ("cheek/r-cheek-volume-incr", 0.85),
    # Big sparkling expressive baby eyes + cute tiny button nose
    ("eyes/l-eye-scale-incr", 1.00),
    ("eyes/r-eye-scale-incr", 1.00),
    ("nose/nose-scale-vert-decr", 0.45),
    ("nose/nose-point-up", 0.40),
    ("nose/nose-volume-decr", 0.25),
    # Confident little prodigy smirk showing tiny baby front teeth + cocky raised eyebrow!
    ("mouth/mouth-angles-up", 0.72),
    ("expression/units/caucasian/mouth-corner-puller", 0.58),
    ("expression/units/caucasian/mouth-open", 0.16),
    ("expression/units/caucasian/mouth-parling", 0.38),
    ("expression/units/caucasian/eyebrows-left-up", 0.60),
    ("expression/units/caucasian/eye-left-opened-up", 0.35),
    ("expression/units/caucasian/eye-right-opened-up", 0.25),
]


def shaped(V):
    V = V.copy()
    for n, w in RECIPE:
        V += w * target(n, len(V))
    return V

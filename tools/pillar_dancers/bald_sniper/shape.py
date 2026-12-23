"""Unhinged Bald Sniper Dad body shape on MakeHuman HM08 (v3):
heavy-set middle-aged Peter-Griffin build with broad round beer gut, full glutes/hips,
thick fleshy arms, double chin, round jowly head, bulbous flushed nose, expressive wide cartoon eyes,
manic gap-tooth grin, and worried arched brows."""
from mh import target

RECIPE = [
    ("macrodetails/caucasian-male-young", 0.35),
    ("macrodetails/caucasian-male-old", 0.65),
    # Blend averagemuscle + minmuscle at maxweight so arms/legs stay thick & fleshy (not scrawny!)
    ("macrodetails/universal-male-old-averagemuscle-maxweight", 0.35),
    ("macrodetails/universal-male-old-minmuscle-maxweight", 0.30),
    ("macrodetails/universal-male-young-averagemuscle-maxweight", 0.20),
    ("macrodetails/universal-male-young-minmuscle-maxweight", 0.15),
    # Broad heavy torso, beer gut, and full Peter-Griffin rear!
    ("torso/measure-waist-circ-incr", 1.00),
    ("torso/measure-shoulder-dist-incr", 0.35),
    ("stomach/stomach-pregnant-incr", 0.42),
    ("buttocks/buttocks-volume-incr", 0.90),
    # Round jowly middle-aged head with double chin
    ("head/head-round", 0.65),
    ("head/head-fat-incr", 1.00),
    ("head/head-age-incr", 0.55),
    ("cheek/l-cheek-volume-incr", 0.75),
    ("cheek/r-cheek-volume-incr", 0.75),
    ("chin/chin-width-incr", 0.75),
    ("chin/chin-height-incr", 0.25),
    # Plump bulbous nose & large expressive cartoon eyes (framed cleanly by eyelids!)
    ("nose/nose-volume-incr", 0.85),
    ("nose/nose-scale-horiz-incr", 0.55),
    ("eyes/l-eye-scale-incr", 0.85),
    ("eyes/r-eye-scale-incr", 0.92),
    # Wide unhinged manic grin with visible open teeth & worried brows
    ("mouth/mouth-scale-horiz-incr", 0.65),
    ("mouth/mouth-angles-up", 0.75),
    ("expression/units/caucasian/mouth-open", 0.28),
    ("expression/units/caucasian/mouth-corner-puller", 0.80),
    ("expression/units/caucasian/mouth-parling", 0.70),
    ("expression/units/caucasian/eye-left-opened-up", 0.55),
    ("expression/units/caucasian/eye-right-opened-up", 0.62),
    ("expression/units/caucasian/eyebrows-left-up", 0.65),
    ("expression/units/caucasian/eyebrows-right-up", 0.45),
]


def shaped(V):
    V = V.copy()
    for n, w in RECIPE:
        V += w * target(n, len(V))
    return V

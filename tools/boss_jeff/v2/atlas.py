"""Atlas layout and garment lines shared by geo.py, build_parts.py and tex.py. Rects are (x0, x1, y0, y1), y up."""
import math
MATS = ["head", "body", "cloth", "cards", "lens", "poo", "blush", "drool"]
TAGS = ["skin", "lips", "scalp", "mouth", "teeth", "gums", "tongue", "eye", "top", "shorts", "boot", "sole", "gold", "gem", "white", "enamel", "bangle", "nail", "cape", "hat", "band", "bandana", "heel", "hair", "goatee", "brow", "lash", "feather", "fringe", "lens", "poo"]
T = {n: i for i, n in enumerate(TAGS)}
RECT = dict(face=(.004, .996, .17, .996), eye=(.004, .154, .008, .158), mouth=(.17, .33, .09, .16), teeth=(.17, .33, .01, .08), gums=(.35, .5, .09, .16), tongue=(.35, .5, .01, .08),
            body=(0, 1, 0, 1), hands=(.66, .995, .16, .60),
            cape=(.5, 1, .5, 1), boot=(0, .5, .6, 1), hat=(0, .5, .3, .6), band=(0, .5, .24, .295), bandana=(.5, .79, .26, .495), sole=(.8, 1, .4, .495), gold=(.8, 1, .26, .395), gem=(.5, .59, .15, .25),
            white=(.6, .69, .15, .25), enamel=(.7, .79, .15, .25), bangle=(.8, 1, .15, .25), nail=(0, .1, .15, .235), heel=(.11, .3, .15, .235))
CARD = dict(hair=(0, .5, .3, 1), goatee=(.5, .6, .3, 1), brow=(.6, .7, .3, 1), feather=(.7, 1, .3, 1), fringe=(0, .5, 0, .28), dark=(.52, .56, .04, .08))
g = lambda x, s: math.exp(-(x / s) ** 2)
def _s(a, b, x): t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def top_t(x, y): return (1.425 + .022 * g(abs(x) - .085, .045) - .030 * g(x, .030)) if y < -.02 else 1.425 - .035 * _s(-.02, .06, y)
def top_b(x, y): return 1.195 - .022 * g(x, .05) * (y < 0)
def sh_w(x, y): return .985 + .012 * _s(-.04, .08, y) - .018 * _s(-.03, -.10, y)
def sh_h(x, y): return .842 + .010 * _s(.0, .08, y) + .030 * _s(.10, .20, abs(x))

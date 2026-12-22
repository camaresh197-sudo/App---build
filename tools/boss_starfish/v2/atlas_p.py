"""Atlas layout for Patrick v2. Rects are (x0, x1, y0, y1), y up."""
MATS = ["head", "body", "cloth"]
TAGS = ["skin", "lips", "mouth", "teeth", "gums", "tongue", "eye", "lid", "tee", "jeans", "vest", "boot", "sole", "metal", "leather", "pink", "lace", "gem", "rag", "hair", "tape", "plaster", "glove", "bump"]
T = {n: i for i, n in enumerate(TAGS)}
RECT = dict(front=(.004, .60, .40, .996), back=(.606, .996, .606, .996), eye=(.61, .795, .41, .595), lid=(.81, .995, .41, .595), lips=(.01, .30, .25, .385), mouth=(.32, .60, .25, .385), teeth=(.62, .80, .25, .385), gums=(.82, .90, .25, .385), tongue=(.92, .99, .25, .385),
            neck=(.01, .49, .01, .235), tail=(.51, .90, .01, .235), bump=(.92, .99, .02, .225), glove=(0, 1, 0, 1), body=(0, 1, 0, 1),
            vest=(0, 1, .56, 1), boot=(0, .5, .12, .55), sole=(.52, .75, .40, .55), leather=(.77, 1, .40, .55), metal=(.52, .64, .27, .38), pink=(.66, .80, .27, .38), lace=(.82, .90, .27, .38), gem=(.92, 1, .27, .38), rag=(.52, .75, .14, .25), plaster=(.77, 1, .14, .25))
CARD = dict(hair=(0, .5, .0, .115), tape=(.52, .75, .02, .12))
VEST_Z = (.90, 1.36)          # v range of the vest: z + .6 * (.24 - r)

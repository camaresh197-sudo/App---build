"""Points traced from the user's head picture (2576 x 752: his left profile, front, right profile) and how its pixels sit in the model's space.
Heights are front pixels; the profile sits 3 px lower. Metres above the bare foot, he faces -Y."""
import numpy as np
PX = .000495; CX = 1287.5; EYE_PX = 372.0; EYE_Z = 1.6605; X0 = 252.0; Y0 = -.1590; DY = 3.0      # metres per pixel, middle of the face, eye line, cornea in the profile, profile offset
def fx(d): return np.asarray(d, float) * PX
def fz(y): return EYE_Z - (np.asarray(y, float) - EYE_PX) * PX
def py(x): return Y0 + (np.asarray(x, float) - X0) * PX
def to_front(P, up=0.0): return np.stack([P[..., 0] / PX + CX, (EYE_Z + up - P[..., 2]) / PX + EYE_PX], -1)
def to_side(P, up=0.0): return np.stack([(P[..., 1] - Y0) / PX + X0, (EYE_Z + up - P[..., 2]) / PX + EYE_PX + DY], -1)
# bare outline seen from the front: half width at each height (beard thickness taken off)
JAW = [(400, 152), (420, 152), (440, 151.5), (460, 150), (480, 147), (500, 142), (520, 136), (540, 128), (560, 117.5), (580, 102), (595, 86), (608, 68), (618, 46), (624, 22)]
# bare profile on the midline, forehead -> throat (profile pixels)
JAWLINE = [(275, 626), (300, 628), (340, 624), (375, 608), (405, 588), (428, 565), (440, 540), (446, 505)]; TUCK = .008; RIDGE = .0012      # jaw edge in the profile, chin to ear; how far the neck sits in under it
PROF = [(210, 303), (204, 325), (201, 341), (216, 364), (200, 400), (171, 446), (184, 465), (203, 470), (203, 486), (210, 503), (217, 513), (211, 524), (216, 537), (221, 549), (215.5, 570), (219, 588), (228, 602), (246, 613), (288, 621), (326, 630), (347, 654)]
LID_UP = [(101, 375.5), (97, 371.8), (91, 368.2), (82, 365.6), (72, 364.8), (62, 365.8), (55, 369.6), (47, 375), (42, 376.8), (37, 377.5)]; LID_LO = [(101, 375.5), (97, 379.8), (91.5, 383.2), (82, 385.8), (72, 386.6), (60, 385.6), (51, 383.6), (44, 381.2), (37, 377.5)]
IRIS = (71.2, 373.0, 13.6)
BROW = [(25.5, 332, 11), (37.5, 331, 10), (52.5, 333, 9), (72.5, 334, 8.5), (92.5, 332, 7.5), (107.5, 336, 7), (119.5, 344, 6), (129.5, 356, 3)]
LIP_TOP = [(61, 514), (47, 509.5), (30, 503), (10, 498.5), (0, 500)]; LIP_MID = [(61, 514), (37.5, 511.5), (17, 510.3), (0, 511.8)]; LIP_LOW = [(61, 514), (47, 514.3), (39, 518.5), (27, 526.5), (12, 532.5), (0, 533.5)]
MOUTH_CORNER_Y = 258.0
NOSE = {7098: (40, 444.5, 224), 7057: (36.5, 459.5, 238), 7084: (26.5, 454, 207), 7119: (31, 466.5, 233), 7051: (35, 428, 231),      # MakeHuman vertex: half width, height, profile px; these five steer the warp
        7043: (15, 456.5, 193), 7124: (20, 454.5, 199), 7085: (32, 457, 219), 7080: (33.5, 462, 230), 7055: (30, 465.5, 231), 7044: (14, 452, 190), 7127: (21, 449, 195), 7056: (30, 447.5, 206), 7081: (36, 450, 220), 7099: (39.5, 452, 233),
        11673: (39.5, 444, 236), 7071: (6, 462, 187), 7070: (10, 459.5, 189), 7069: (10.5, 463, 197), 7072: (11, 465, 208), 7073: (10.5, 467, 213), 7077: (15, 470, 221), 7120: (22, 470.5, 225), 7121: (28.5, 470, 229), 7053: (37.5, 434, 236), 11750: (46, 469, 244), 7063: (7, 443, 173.5), 7062: (14, 445, 178), 7045: (19, 446, 185), 7066: (10, 454, 179), 7060: (14.5, 437, 181), 7046: (22, 439, 188)}
CREASE = [(39, 368), (49, 360.5), (61, 356.5), (73, 355), (85, 357), (97, 362), (107, 370)]; CORNER_PX = 287      # fold of the upper lid; how far back the outer corner sits
BALL = (71.2, 373.0, 255.0, .0149)                     # eyeball: middle of the iris, its front in the profile, radius in metres
LIP_DEPTH = dict(top=[(0, 205), (10, 204), (30, 213), (47, 231), (61, 258)], mid=[(0, 217), (17, 219), (37, 232), (61, 258)], low=[(0, 216), (12, 217), (30, 226), (47, 242), (61, 258)])      # distance from the middle -> profile px
BROW_DEPTH = [(25, 333, 212), (52, 333, 221), (72, 334, 235), (92, 333, 257), (107, 337, 284), (120, 345, 307), (28, 351, 223), (50, 347, 233), (72, 349, 243), (95, 350, 268), (112, 357, 296), (120, 373, 306), (52, 399, 258), (70, 401, 259), (86, 399, 266), (100, 394, 281)]      # brow ridge, the soft fold down to the lid, the skin under the eye: distance, height, profile px
NOSE_WIDTH = .885; NOSTRIL_UP = .0008      # widths of the nose targets; how much further up the nostril hollows go (m)
ALA_CREASE = [(208, 449), (219, 443), (231, 444), (240, 453), (242, 465), (236, 473)]      # side picture: the groove over and behind the ala
SILL = [(32, 461.5), (25, 464.5), (18, 465.5), (11, 463.5)]      # front picture: the rim of skin under each nostril
WHITE, WHITE_SIDE = (.63, .57, .545), (.59, .475, .455)      # the whites of his eyes, pinker towards the corners


def eye_white(d, y):
    """colour of the white at d px from the middle and picture height y, shaded by the upper lid; the eyeballs and the skin that passes through them share it"""
    import numpy as np
    S = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    lid = np.interp(d, *zip(*sorted(LID_UP))); side = S(9, 30, np.abs(d - BALL[0]))[..., None]
    return (np.array(WHITE) * (1 - side) + np.array(WHITE_SIDE) * side) * (.52 + .48 * S(lid - .5, lid + 9, y))[..., None]


PROF_NOSE = [(346, 204), (353, 210.5), (359, 216.5), (365, 219), (371, 217.5), (378, 213.5), (386, 208.5), (396, 203.5), (408, 196), (420, 187), (432, 177), (441, 172.5), (448, 171.5), (456, 173), (462, 176), (466, 184), (470, 193), (476, 202)]      # side outline of the nose: height, profile px
LIP_ROLL, LIP_HOLLOW, LIP_CORNER = .0011, .0021, .0002      # metres: lower lip forward, hollow under it and at the mouth corners back
EAR_DEEPEN = .75      # how much the ear's own folds are exaggerated
EAR_FOLDS = [(475, 428, 8, -2.2), (479, 404, 4.5, -2.0), (459, 431, 3.5, -1.8), (449, 428, 3.5, 2.0), (481, 379, 4, -1.6), (463, 453, 3, 1.0)]      # side picture px, radius mm, depth mm (out is +): concha, its upper part, canal, tragus, upper hollow, antitragus
EAR_TAPER = [(346, 154), (357, 158), (366, 167), (377, 176), (392, 181), (408, 180), (430, 171), (450, 164), (465, 157), (480, 150)]      # front picture: height -> how far the ear may stick out
EAR = (442.0, 524.0, 356.0, 488.0, 182.0)              # profile box, reach from the middle
NECK = [(585, 121), (600, 121), (620, 123), (640, 127)]; NECK_BACK = [(578, 548), (586, 580), (603, 612)]
SKULL_BACK = [(616, 260), (626, 330), (614, 420), (596, 480)]; SKULL_TOP = [(270, 208), (340, 168), (430, 148), (520, 160), (585, 208)]      # under two to three centimetres of hair
# beard: the edge on the cheek as the front sees it (distance from the middle, height), and the same edge in the profile; the edge behind the jaw
BEARD_FRONT = [(0, 467), (12, 466), (30, 469), (45, 475), (60, 483), (74, 494), (83, 508), (90, 512), (98, 505), (108, 494), (118, 482), (130, 466), (142, 448), (150, 430)]
BEARD_SIDE = [(300, 522), (318, 508), (338, 496), (356, 482), (370, 466), (380, 448), (386, 425), (388, 395)]
BEARD_BACK = [(424, 385), (421, 440), (424, 480), (436, 505), (444, 528), (440, 552), (428, 576), (410, 600), (385, 622), (350, 640)]

# hair, beard and brow regions of the picture, for the textures. Front tables are (distance from the middle, height); side tables are picture px
HAIRLINE_FRONT = [(0, 238), (32, 233), (62, 240), (92, 262), (112, 280), (130, 288), (145, 302), (149, 335), (152, 372), (158, 400)]      # where the forehead stops
HAIR_FRONT = [(88, 14), (100, 66), (120, 106), (150, 148), (200, 176), (250, 192), (300, 192), (340, 188), (360, 180), (380, 170), (400, 160)]      # outer edge of the hair: height -> half width
HAIR_SIDE = [(196, 285), (186, 250), (195, 215), (215, 190), (240, 165), (275, 140), (325, 118), (400, 100), (460, 112), (525, 126), (560, 150), (600, 170), (622, 192), (640, 228), (650, 270), (655, 320), (653, 360), (643, 410), (628, 448), (612, 482), (598, 515), (585, 540), (574, 546)]      # outer edge, fringe tip over the top to the nape
HAIRLINE_SIDE = [(196, 285), (240, 282), (300, 290), (345, 296), (372, 320), (386, 350), (389, 374), (384, 400), (382, 430), (385, 448), (418, 450), (421, 420), (432, 386), (448, 372), (466, 362), (500, 358), (522, 386), (524, 428), (512, 470), (520, 518), (548, 545), (574, 546)]      # where the hair stops on the skin, fringe to nape
BEARD_SIDE_AREA = [(188, 468), (232, 474), (262, 490), (288, 488), (312, 476), (336, 464), (355, 450), (369, 436), (378, 418), (383, 398), (387, 370), (430, 370), (429, 394), (421, 414), (420, 442), (422, 466), (426, 482), (432, 500), (440, 520), (444, 528), (440, 552), (428, 576), (410, 600), (385, 622), (350, 642), (330, 648), (275, 636), (232, 624), (210, 594), (200, 572), (204, 552), (184, 505)]
SIDEBURN = [(388, 366), (429, 366), (428, 394), (421, 414), (420, 448), (422, 468), (358, 468), (352, 452), (368, 438), (379, 420), (383, 398), (387, 370)]      # where it is solid from the temple into the beard
BEARD_OUTLINE = [(178, 430), (178, 445), (160, 470), (153, 500), (147, 520), (141, 540), (132, 560), (120, 580), (98, 601), (62, 624), (30, 634), (0, 636)]      # front picture: the beard's outer edge down to the chin
LIPS_SIDE = [(198, 500), (213, 503), (232, 508), (259, 515), (248, 528), (232, 535), (214, 538), (202, 528), (208, 515)]
BROW_SIDE = [(204, 340, 9), (232, 332, 11), (262, 334, 10), (292, 343, 8), (322, 357, 5)]
EYE_SIDE = [(206, 372), (222, 362), (248, 364), (282, 377), (262, 388), (232, 390), (212, 384)]

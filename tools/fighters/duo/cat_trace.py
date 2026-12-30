"""The cat's head as drawn on her sheet, traced by hand in picture pixels, and how those pixels map to metres.
Front = the big head close-up (one half traced, mirrored), side = the standing side profile. Metres: she faces -Y, x = her left, z up."""
import numpy as np
PX, CX, EYE_H, EYE_Z = .00069, 1169.0, 182.0, .343          # front close-up: metres per pixel, middle, height of the eyes there and on the model
SPX, SX0, SEYE_H, NOSE_Y = .00172, 47.0, 169.0, -.216       # side profile: metres per pixel, nose tip, eye height, where the nose tip sits
FRONT, SIDE = (1040, 55, 1290, 325), (40, 110, 165, 240)    # the windows compared


def fz(h): return EYE_Z - (np.asarray(h, float) - EYE_H) * PX
def fx(d): return np.asarray(d, float) * PX
def sy(p): return NOSE_Y + (np.asarray(p, float) - SX0) * SPX
def sz(h): return EYE_Z - (np.asarray(h, float) - SEYE_H) * SPX
def front_px(P): P = np.asarray(P, float); return np.stack([P[..., 0] / PX + CX, (EYE_Z - P[..., 2]) / PX + EYE_H], -1)
def side_px(P): P = np.asarray(P, float); return np.stack([(P[..., 1] - NOSE_Y) / SPX + SX0, (EYE_Z - P[..., 2]) / SPX + SEYE_H], -1)


# front, distance from the middle and height
EYE_UP = [(20.5, 189), (22, 183), (26, 177), (32, 172), (39, 170), (46, 170.5), (51, 173), (54, 177)]        # inner corner to outer corner
EYE_LOW = [(20.5, 189), (24, 191.5), (30, 193.8), (37, 194.3), (43, 192.5), (49, 188), (53, 182.5), (54, 177)]
EYE_MID = (37.6, 182.3)
NOSE = [(0, 217.5), (8, 217), (14, 218), (17, 220.5), (16.5, 223), (12, 226), (7, 229.5), (3, 233), (0, 234.5)]      # the bare leather
NOSTRIL = [(6.5, 222.5), (10, 221), (13.5, 221.5), (14, 224), (10.5, 225.5), (8, 226.5)]
MOUTH = [(0, 234), (0, 243.5), (5, 246), (10, 248.4), (16, 250.2), (22, 250.8), (27, 249)]
EAR_OUT = [(89, 152), (91.5, 135), (94, 112), (94, 95), (92.5, 80), (90, 69)]                                 # outer edge, base to tip
EAR_IN = [(36, 107), (47, 97), (59, 86), (71, 76), (81, 70.5), (90, 69)]                                       # inner edge, base to tip
CHIN_H = 268.0
WHISKER = [[(38, 226.6), (81, 230.8), (129, 251.8)], [(46, 233.2), (81, 245.8), (111, 263.8)], [(46, 236.8), (79, 251.8), (117, 289)], [(41, 238.6), (73, 256.6), (105, 297.4)], [(34, 242.8), (62, 262.6), (77, 285.4)], [(26, 244.6), (39, 261.4), (46, 277)], [(47, 235), (68, 242), (90, 252)], [(42, 231), (70, 236), (104, 249)], [(30, 243.5), (50, 262), (60, 280)]]   # root, middle, tip
BROW = [[(29, 148), (38, 125), (48, 110)], [(31, 152), (44, 135), (64, 123)], [(35, 154), (49, 142), (70, 136)], [(33, 150), (42, 131), (55, 116)]]
PUPIL, PUPIL_HALF = (38.0, 180.8), (4.5, 9.6)
SPOT = [(26 + 5.6 * j, h + .9 * j) for h in (226, 231.5, 237) for j in range(5)]      # rows of dark spots the whiskers grow from
# side: middle line from the crown over nose and chin to the throat (her short face fur included), and how deep that fur is there in metres
PROFILE = [(80, 139.5, .0045), (72, 142, .0045), (66, 146, .004), (61, 150, .0035), (57, 155, .003), (54.6, 160, .0025), (54.6, 166, .002), (53.6, 171, .0015), (51, 175, .001), (48.4, 179, .0004), (47, 182, 0), (47.4, 185, 0), (49, 188.5, .0008), (50.5, 191.5, .001), (53, 195, .0015), (56.5, 198.5, .002), (61, 201.6, .0025), (66, 202.6, .003)]
EAR_SIDE = [(86, 142), (87, 130), (92, 121), (100, 128), (106, 138), (108, 150)]                              # near ear: front edge, tip, back edge
EYE_SIDE = [(65.5, 167), (70, 165), (75, 165.6), (74.6, 169), (70.5, 174.6), (66.5, 172.5)]                     # the opening seen from the side
EYE_SIDE_FRONT = 65.0                                                                                         # where the clear front of the eye stands
# the standing views of the whole cat, same scale as the side view of the head: window, and the column of her middle line
BSIDE = (30, 105, 440, 385); BFRONT, BFX = (360, 105, 490, 385), 423.8; BBACK, BBX = (490, 105, 670, 385), 556.8
BS = (30, 105, 372, 385)      # the part of the side window that is only her
def bfront_px(P): return np.stack([BFX + P[:, 0] / SPX, side_px(P)[:, 1]], 1)

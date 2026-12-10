#!/usr/bin/env python3
"""Clipping check for the hero's hair over his whole dance cycle (Wren v37).
probe_moves.gd dumps, per sampled frame, every body/hat/hand vertex near the head in head-bone space; a vertex inside
the hair layer (between its inner and outer surfaces, lower edge to crown) is a clip. Hat vertices are listed apart: the hat sits
on the hair, its crown is checked by render.
    python3 tools/hero_hair/check_hair.py HEAD_VERTS.txt MOVES.txt
"""
import math, sys, collections
sys.path.insert(0, __import__("os").path.dirname(__file__))
from build_hair import hair_field, ZC

R, RI, ytop, edge = hair_field(sys.argv[1])
hits = collections.Counter(); where = collections.defaultdict(list); frames = set()
for line in open(sys.argv[2]):
    a = line.split()
    fr, gest, part = a[0], a[1], a[2]
    x, y, z = map(float, a[3:6]); frames.add(fr)
    t = math.atan2(x, z - ZC); r = math.hypot(x, z - ZC)
    if y < edge(t) or y > ytop: continue
    o = R(t, y)
    if o is None: continue                      # under the hair's real lower edge
    depth = o - r
    if depth > 0 and r > RI(t, y) - 0.003:     # in the hair layer (under it is skull, or air under the hanging curtain)
        k = (gest, part); hits[k] += 1
        if len(where[k]) < 3 or depth > max(w[0] for w in where[k]): where[k].append((round(depth, 4), fr, round(y, 3), round(math.degrees(t))))
print("frames", len(frames))
for k, n in hits.most_common():
    print("%-8s %-28s %6d  deepest %s" % (k[0], k[1], n, max(where[k])))
if not hits: print("NO CLIPS")

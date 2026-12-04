#!/usr/bin/env python3
"""Neck vs head proportions of the game hero, checked against ANSUR (1988 U.S. Army men, n=1774).

1. Dump head-space vertices from the running game:
     python3 tools/gd/gd.py run --show headdims -- /tmp/verts.txt 0 headdims
2. Get the ANSUR men file (public, Penn State OpenLab): https://tools.openlab.psu.edu/publicData/ansurMen.csv
3. python3 tools/neck_dims.py /tmp/verts.txt [ansurMen.csv]

Head breadth = widest 5 mm slice above the ears (y 0.04-0.08); head circumference = largest convex-hull slice
perimeter above the brow (y 0.02-0.07); neck = the head skin just below the jaw (y -0.165..-0.140), larynx level.
Ratios are scale-free, so the stylised (about 1.3x) head is compared on proportion, not size.
"""
import csv
import math
import statistics as st
import sys

ANSUR_FALLBACK = {   # means and sd from the file above (Wren v26, 2026-12-03)
    "larynx/breadth": (2.504, 0.127), "larynx/headcirc": (0.669, 0.030), "base/larynx": (1.076, 0.023)}


def hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    def cr(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def perim(h):
    return sum(math.dist(h[i], h[(i + 1) % len(h)]) for i in range(len(h)))


def slices(verts, y0, y1, step=0.005):
    out, y = [], y0
    while y < y1:
        s = [(x, z) for x, yy, z in verts if y <= yy < y + step]
        if len(s) > 10:
            xs = [p[0] for p in s]
            out.append((y, max(xs) - min(xs), perim(hull(s))))
        y += step
    return out


def ansur(path):
    rows = list(csv.DictReader(open(path)))
    def r(a, b):
        v = [float(x[a]) / float(x[b]) for x in rows if x[a] and x[b]]
        return st.mean(v), st.stdev(v)
    return {"larynx/breadth": r("NECK_CIRC-OVER_LARYNX", "HEAD_BRTH"),
            "larynx/headcirc": r("NECK_CIRC-OVER_LARYNX", "HEAD_CIRC"),
            "base/larynx": r("NECK_CIRC-BASE", "NECK_CIRC-OVER_LARYNX")}


def main():
    head = [tuple(map(float, l.split()[1:4])) for l in open(sys.argv[1]) if l.startswith("head ")]
    ref = ansur(sys.argv[2]) if len(sys.argv) > 2 else ANSUR_FALLBACK
    breadth = max(w for _, w, _ in slices(head, 0.04, 0.08))
    hcirc = max(c for _, _, c in slices(head, 0.02, 0.07))
    neck = st.mean(c for _, _, c in slices(head, -0.165, -0.140))
    print("head breadth %.1f mm, head circ %.1f mm, neck circ (larynx) %.1f mm" % (breadth * 1e3, hcirc * 1e3, neck * 1e3))
    for name, val in (("larynx/breadth", neck / breadth), ("larynx/headcirc", neck / hcirc)):
        m, sd = ref[name]
        print("%-16s game %.3f  ANSUR %.3f +- %.3f  (%+.1f sd)" % (name, val, m, sd, (val - m) / sd))


if __name__ == "__main__":
    main()

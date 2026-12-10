#!/usr/bin/env python3
"""Medium-length black hair for the hero (Wren v37; user: "Give the hero medium length black hair. Nothing super fancy.
Just no clipping and don't make it raise face count an extremely high amount").

The hair is built from the hero's real head, not from an ideal ellipsoid (the old _hair_cap in hero3d.gd used HEAD_A/B/C
centred on the head bone, but the skull's centre sits ~3.5 cm behind it, so that cap cut through the skin).

Input: every drawn mesh near the head in head-bone space (x right, y up, z forward), vertices and faces, from
probe_head.gd:  xvfb-run -a godot --path godot/hula --rendering-driver opengl3 -s tools/hero_hair/probe_head.gd -- HEAD.txt
Output: godot/hula/data/hero_hair.json (vertices in head space + triangle indices), loaded by hero3d.gd _med_hair().

Shape: a grid of 64 columns round the skull axis (x = 0, z = ZC) x 26 rows: horizontal rays from the lower edge up to
YC, then rays fanning up from (0, YC, ZC) to 84 deg (horizontal rays sampled the flat crown badly). Each grid point
sits on its ray at the TRUE 3D distance OFF(y) from the skin (the skin's triangles sampled every 1 mm,
nearest-point distance): a binned max-radius map overshot by several mm on the dome and at the temples, and that extra
thickness showed through the hat band when the hat tipped. OFF is 1.2 mm where the hat can reach (the tipping hat's crown
and band come to the skull itself in the dance cycle) and ~1.2 cm below the brim. Under the skull's widest point the hair
hangs straight (running max of the radius down each column), so it covers the ears and reaches the nape. The lower edge
runs high over the forehead, drops at the temples into short sideburns, covers the ears and is longest at the back. A
short inner shell and a rim give the lower edge thickness.

    python3 tools/hero_hair/build_hair.py HEAD.txt godot/hula/data/hero_hair.json
"""
import json, math, sys
import numpy as np
from scipy.spatial import cKDTree

ZC = -0.035                 # skull axis (x = 0, z = ZC): the skin runs z -0.16 .. +0.12 around it
SEG, IN_ROWS = 64, 8
SAMPLE = 0.001              # skin triangles are sampled this finely for the distance queries
# lower edge of the hair (head-space y) by angle from the front, degrees: forehead, over the brows' ends, temple,
# sideburn in front of the ear, over the ear (lobe at y -0.035), behind the ear, nape
EDGE = [(0, 0.115), (35, 0.105), (55, 0.075), (70, 0.025), (80, -0.03), (95, -0.065), (130, -0.092), (180, -0.115)]
HAT_OFF = 0.0012


def smooth(a, b, x):
    u = min(1.0, max(0.0, (x - a) / (b - a))); return u * u * (3 - 2 * u)


def OFF(y):
    """hair thickness over the skin: 1.2 mm where the hat can reach (above y 0.05), ~1.2 cm below the brim (y < -0.01),
    flaring 4 mm more at the ends (8 mm put the end of the back curtain round the collar when the head tips back)"""
    return HAT_OFF + (0.012 - HAT_OFF) * smooth(0.05, -0.01, y) + 0.004 * smooth(-0.02, -0.11, y)


def edge_y(th):
    a = abs(math.degrees(th))
    for (a0, y0), (a1, y1) in zip(EDGE, EDGE[1:]):
        if a <= a1:
            u = (a - a0) / (a1 - a0); u = u * u * (3 - 2 * u)
            return y0 + (y1 - y0) * u
    return EDGE[-1][1]


def load(path):
    """head meshes only (the body, hat and hands are under Skeleton3D): dense points sampled on their triangles"""
    verts, faces = {}, {}
    for line in open(path):
        a = line.split()
        if "medhair" in line: continue                   # the hair itself, if the dump was taken with it on
        if a[0] == "F":
            if a[1] == "Skeleton3D": continue
            faces.setdefault(a[1] + "/" + a[2], []).append([int(a[3]), int(a[4]), int(a[5])])
        else:
            if a[0] == "Skeleton3D": continue
            verts.setdefault(a[0] + "/" + a[1], []).append([float(v) for v in a[2:5]])
    pts = []
    for k, v in verts.items():
        V = np.array(v); pts.append(V)
        if k not in faces: continue
        F = np.array(faces[k]); A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        e = np.maximum(np.maximum(np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1)), np.linalg.norm(A - C, axis=1))
        n = np.ceil(e / SAMPLE).astype(int)
        for m in np.unique(n[n > 1]):
            sel = n == m
            uv = np.array([(i / m, j / m) for i in range(m + 1) for j in range(m + 1 - i)])
            a_, b_, c_ = A[sel], B[sel], C[sel]
            pts.append((a_[:, None, :] * (1 - uv[:, 0] - uv[:, 1])[None, :, None] + b_[:, None, :] * uv[None, :, 0, None]
                        + c_[:, None, :] * uv[None, :, 1, None]).reshape(-1, 3))
    return np.vstack(pts)


YC = 0.03                   # above this height the rays fan out from (0, YC, ZC): the skull's flat crown is sampled evenly
N_H, N_S = 10, 16           # rows: horizontal rays from the lower edge up to YC (the hanging part), then rays fanning up to 84 deg
PHI_TOP = math.radians(84)
COVER_Y = 0.065             # below this (the hat's lowest reach and the ear tops) the grid covers every skin bulge


def march(tree, O, D, off, r0=0.26, step=0.0005):
    """per ray (origin O, unit direction D): the distance r along it where the point O + D r is first `off` from the skin,
    coming in from outside (r0 clears the whole head; 0 if the ray never comes that close)"""
    off = off.ravel(); O = O.reshape(-1, 3); D = D.reshape(-1, 3)
    ub = float(off.max()) + 1e-4
    r = np.full(len(O), r0); active = np.ones(len(O), bool)
    while active.any():
        idx = np.flatnonzero(active)
        rn = r[idx] - step
        d, _ = tree.query(O[idx] + D[idx] * rn[:, None], distance_upper_bound=ub)
        stop = (d < off[idx]) | (rn <= 0.0)
        r[idx[~stop]] = rn[~stop]
        s = idx[stop]; lo, hi = rn[stop], rn[stop] + step
        for _ in range(10):                              # bisect between the last clear distance and the first too-close one
            mid = (lo + hi) / 2
            dm, _ = tree.query(O[s] + D[s] * mid[:, None], distance_upper_bound=ub)
            ok = dm >= off[s]
            hi = np.where(ok, mid, hi); lo = np.where(ok, lo, mid)
        r[s] = np.where(rn[stop] <= 0.0, 0.0, hi)
        active[s] = False
    return r


def rays(th, ye):
    """origin, direction and nominal height of every grid ray: rows x columns"""
    rows = N_H + N_S
    O = np.zeros((rows, SEG, 3)); D = np.zeros((rows, SEG, 3)); H = np.zeros((rows, SEG), bool)
    for c, (t, e) in enumerate(zip(th, ye)):
        st, ct = math.sin(t), math.cos(t)
        if e < YC:
            for k in range(N_H):
                O[k, c] = (0.0, e + (YC - e) * k / N_H, ZC); D[k, c] = (st, 0.0, ct); H[k, c] = True
            phis = [PHI_TOP * (j / (N_S - 1)) ** 0.9 for j in range(N_S)]
            for j, ph in enumerate(phis):
                O[N_H + j, c] = (0.0, YC, ZC); D[N_H + j, c] = (st * math.cos(ph), math.sin(ph), ct * math.cos(ph))
        else:                                            # the edge is above YC (forehead): every row fans out from the centre
            ph0 = math.atan2(e - YC, 0.115)
            for k in range(rows):
                ph = ph0 + (PHI_TOP - ph0) * (k / (rows - 1)) ** 0.9
                O[k, c] = (0.0, YC, ZC); D[k, c] = (st * math.cos(ph), math.sin(ph), ct * math.cos(ph))
    return O, D, H


def build(src):
    pts = load(src)
    tree = cKDTree(pts)
    th = np.array([-math.pi + 2 * math.pi * i / SEG for i in range(SEG)])
    ye = np.array([edge_y(t) for t in th])
    O, D, H = rays(th, ye)
    # thickness by the ray's nominal height (where it meets the head): horizontal rays at their y, fanned rays near the top
    yn = np.where(H, O[..., 1], O[..., 1] + D[..., 1] * 0.1)
    off = np.vectorize(OFF)(yn)
    R = march(tree, O, D, off).reshape(H.shape)
    P = O + D * R[..., None]
    h = np.hypot(P[..., 0], P[..., 2] - ZC)
    widest = np.where(~H, h, 0.0).max(axis=0)            # the widest the fanned (upper) hair gets, per column
    for c in range(SEG):                                 # the hanging part: straight down from the widest point above it
        run = widest[c]
        for k in range(N_H - 1, -1, -1):
            if not H[k, c]: continue
            run = max(run, h[k, c])
            h[k, c] = run
            P[k, c, 0] = math.sin(th[c]) * run; P[k, c, 2] = ZC + math.cos(th[c]) * run
    # cover: below the hat line every grid point is at least as far out as any skin between its neighbouring rows and
    # columns, so the flat faces between rows cannot cut a bulge (the ear tops poked 6 mm through between two fanned rows).
    # Not above it: there the window would take a lower, wider row's radius and fatten the hair under the hat.
    pt = np.arctan2(pts[:, 0], pts[:, 2] - ZC); ph = np.hypot(pts[:, 0], pts[:, 2] - ZC)
    pb = np.floor((pt + math.pi) / (2 * math.pi) * SEG).astype(int) % SEG
    order = np.lexsort((pts[:, 1], pb)); pb_s, py_s, ph_s = pb[order], pts[order, 1], ph[order]
    starts = np.searchsorted(pb_s, np.arange(SEG + 1))
    rows = P.shape[0]
    for c in range(SEG):
        for k in range(rows):
            if P[k, c, 1] >= COVER_Y: continue
            y0, y1 = P[max(k - 1, 0), c, 1], P[min(k + 1, rows - 1), c, 1]
            m = 0.0
            for b_ in ((c - 1) % SEG, c):
                ys = py_s[starts[b_]:starts[b_ + 1]]; hs = ph_s[starts[b_]:starts[b_ + 1]]
                i0, i1 = np.searchsorted(ys, min(y0, y1)), np.searchsorted(ys, max(y0, y1), side="right")
                if i1 > i0: m = max(m, float(hs[i0:i1].max()))
            if m + 0.0005 > h[k, c]:
                h[k, c] = m + 0.0005
                P[k, c, 0] = math.sin(th[c]) * h[k, c]; P[k, c, 2] = ZC + math.cos(th[c]) * h[k, c]
    for c in range(SEG):                                 # and hang again below what the cover pushed out
        run = 0.0
        for k in range(rows - 1, -1, -1):
            if not H[k, c]: run = max(run, h[k, c]); continue
            if h[k, c] < run:
                h[k, c] = run; P[k, c, 0] = math.sin(th[c]) * run; P[k, c, 2] = ZC + math.cos(th[c]) * run
            run = h[k, c]
    pole_r = march(tree, np.array([[0.0, YC, ZC]]), np.array([[0.0, 1.0, 0.0]]), np.array([HAT_OFF]))[0]
    pole = np.array([0.0, YC + pole_r, ZC])
    # inner shell: horizontal rows from the edge up 3 cm (to at least YC), HAT_OFF off the skin, and never thinner than
    # the outer hair's own thickness allows (under the hanging part it is the curtain's inside face)
    Yi = ye[None, :] + (np.maximum(ye + 0.03, 0.03) - ye)[None, :] * (np.arange(IN_ROWS)[:, None] / (IN_ROWS - 1))
    Oi = np.zeros(Yi.shape + (3,)); Oi[..., 1] = Yi; Oi[..., 2] = ZC
    Di = np.zeros(Yi.shape + (3,)); Di[..., 0] = np.sin(th)[None, :]; Di[..., 2] = np.cos(th)[None, :]
    Ri = march(tree, Oi, Di, np.full(Yi.shape, HAT_OFF)).reshape(Yi.shape)
    fo = field(P, pole)
    for a in range(IN_ROWS):
        for c in range(SEG):
            o = fo(th[c], Yi[a, c])
            if o is None: o = h[0, c]
            Ri[a, c] = min(max(Ri[a, c], o - OFF(Yi[a, c]) + HAT_OFF), o - 0.0005)
    Pi = Oi + Di * Ri[..., None]
    return dict(pts=pts, th=th, P=P, pole=pole, Pi=Pi, ytop=pole[1])


def field(P, pole):
    """horizontal radius(theta, y) of the outer hair from its grid: 0 above the crown, None under the lower edge"""
    Y = np.concatenate([P[..., 1], np.full((1, SEG), pole[1])])
    Hr = np.concatenate([np.hypot(P[..., 0], P[..., 2] - ZC), np.zeros((1, SEG))])
    def f(t, y):
        u = (t + math.pi) / (2 * math.pi) * SEG; i0 = int(math.floor(u)) % SEG; i1 = (i0 + 1) % SEG; w = u - math.floor(u)
        out = []
        for c in (i0, i1):
            if y < Y[0, c]: return None
            out.append(0.0 if y > Y[-1, c] else float(np.interp(y, Y[:, c], Hr[:, c])))
        return (1 - w) * out[0] + w * out[1]
    return f


def hair_field(src):
    """(outer radius(theta, y), skin-side radius(theta, y), ytop, edge_y) for check_hair.py (None under the lower edge)"""
    g = build(src)
    fo = field(g["P"], g["pole"])
    def fi(t, y):
        o = fo(t, y); return None if o is None else o - OFF(y) + HAT_OFF
    return fo, fi, g["ytop"], edge_y


def main(src, dst):
    g = build(src)
    P, Pi = g["P"], g["Pi"]; rows = P.shape[0]
    V, T = [], []
    def vtx(p): V.append([round(float(c), 5) for c in p]); return len(V) - 1
    outer = [[vtx(P[r, c]) for c in range(SEG)] for r in range(rows)]
    pole = vtx(g["pole"])
    inner = [[vtx(Pi[r, c]) for c in range(SEG)] for r in range(IN_ROWS)]
    for k in range(rows - 1):                          # outward-facing
        for i in range(SEG):
            a, b = outer[k][i], outer[k][(i + 1) % SEG]; c, e = outer[k + 1][i], outer[k + 1][(i + 1) % SEG]
            T += [a, c, b, b, c, e]
    for i in range(SEG): T += [outer[-1][i], pole, outer[-1][(i + 1) % SEG]]
    for k in range(IN_ROWS - 1):                       # inner shell faces the skull
        for i in range(SEG):
            a, b = inner[k][i], inner[k][(i + 1) % SEG]; c, e = inner[k + 1][i], inner[k + 1][(i + 1) % SEG]
            T += [a, b, c, b, e, c]
    for i in range(SEG):                               # the rim under the lower edge
        a, b = outer[0][i], outer[0][(i + 1) % SEG]; c, e = inner[0][i], inner[0][(i + 1) % SEG]
        T += [a, b, c, b, e, c]
    # check: no skin sample point is outside the outer hair where the hair covers it
    fo = field(P, g["pole"]); pts = g["pts"]; bad = 0; worst = 0.0; n = 0
    for p in pts[::7]:
        t = math.atan2(p[0], p[2] - ZC); o = fo(t, p[1])
        if o is None or p[1] > g["ytop"]: continue
        n += 1; d = math.hypot(p[0], p[2] - ZC) - o
        if d > 0: bad += 1; worst = max(worst, d)
    thick = [OFF(y) for y in (0.12, 0.05, 0.02, -0.01, -0.06, -0.12)]
    json.dump({"_note": "hero hair, head-bone space (tools/hero_hair/build_hair.py)", "v": V, "t": T}, open(dst, "w"), separators=(",", ":"))
    print("HAIR verts %d tris %d | skin samples under the hair %d, outside it %d (worst %.4f m) | thickness at y .12/.05/.02/-.01/-.06/-.12: %s"
          % (len(V), len(T) // 3, n, bad, worst, " ".join("%.4f" % x for x in thick)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

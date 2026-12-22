"""Sculpted relief: muscles on the skin, seams and creases on the corset and the lame shorts. Moves vertices of the subdivided body along their normals."""
import numpy as np
from body import ss
from atlas import top_t, top_b, sh_w, sh_h
g = lambda x, s: np.exp(-(x / s) ** 2)
def muscles(P, J):
    x, y, z = P.T; ax = np.abs(x); tr = ax < .24; fr = (y < -.02) & tr; bk = (y > .02) & tr; h = np.zeros(len(P)); L = z - .72
    for zc, w, k in ((1.188, .020, .0050), (1.143, .019, .0052), (1.096, .020, .0050), (1.045, .026, .0032)): h += k * np.exp(-((ax - .032) / .021) ** 4 - ((z - zc) / w) ** 4) * fr                            # eight-pack
    h -= .0042 * g(x, .0065) * ss(.99, 1.02, z) * ss(1.24, 1.21, z) * fr                                                                                                             # linea alba
    h -= .0036 * g(ax - .066 - .02 * (z - 1.08), .008) * ss(1.00, 1.04, z) * ss(1.24, 1.18, z) * fr; h -= .0045 * g((z - .985) - .72 * (ax - .085), .0085) * ss(.050, .080, ax) * ss(.17, .14, ax) * fr; h += .0030 * g((z - 1.006) - .72 * (ax - .085), .012) * ss(.050, .080, ax) * ss(.17, .14, ax) * fr
    for k in range(4): h += .0030 * np.sin(np.clip(((z - (1.215 - .030 * k) + .5 * (ax - .11)) / .030), 0, 1) * np.pi) * ss(.085, .10, ax) * ss(.165, .13, ax) * (y < 0) * tr                                     # serratus fingers
    h -= .0060 * np.exp(-(x / .0085) ** 2 - ((z - 1.033) / .012) ** 2) * fr
    h += (.0046 * g(z - 1.466 - .10 * ax, .0075) - .0042 * g(z - 1.486 - .06 * ax, .009)) * ss(.02, .045, ax) * ss(.21, .165, ax) * (y < .01)                                           # collarbones and the hollow above
    h -= .0045 * g(x, .009) * ss(1.38, 1.42, z) * ss(1.49, 1.45, z) * (y < 0); h -= .0055 * g(x, .010) * ss(1.0, 1.05, z) * ss(1.50, 1.42, z) * bk; h += .0034 * g(ax - .032, .020) * ss(1.0, 1.05, z) * ss(1.24, 1.18, z) * bk                       # sternum, spine, erectors
    h += .0040 * np.exp(-((ax - .110) / .030) ** 2 - ((z - 1.445 - .2 * (ax - .1)) / .020) ** 2) * bk
    lg = (z < .84) & (ax < .3); X = ax - .12; h += lg * (y < 0) * (.0042 * np.exp(-((X - .030) / .022) ** 2 - ((z - .70) / .08) ** 2) + .0048 * np.exp(-((X + .036) / .017) ** 2 - ((z - .605) / .035) ** 2) + .0030 * np.exp(-((X + .004) / .015) ** 2 - ((z - .72) / .08) ** 2) - .0034 * g(X - .014 + .10 * (z - .68), .007) * ss(.55, .60, z) - .0030 * g(X + .022 - .16 * (z - .66), .007) * ss(.54, .58, z) * ss(.80, .74, z))      # quads
    h += lg * (y > 0) * (.0040 * g(np.abs(X) - .022, .012) - .0040 * g(X, .008)) * ss(.55, .62, z) * ss(.80, .72, z)                                                                     # hamstrings
    Q = np.stack([ax, y, z], 1)
    for a, b, e in (("shoulder", "elbow", 0), ("elbow", "wrist", 1)):
        d = J[b] - J[a]; Ln = np.linalg.norm(d); d = d / Ln; s = (Q - J[a]) @ d; per = Q - J[a] - s[:, None] * d; r = np.linalg.norm(per, axis=1); o = np.cross([0, 1., 0], d); o /= np.linalg.norm(o); an = np.arctan2(per @ np.array([0, -1., 0]), per @ o); arm = (ax > .235) * (s > -.02) * (s < Ln + .02) * (r < .09); t = s / Ln          # an: 0 = up/out, pi/2 = front
        if not e:
            h += arm * (.0052 * g(an - 1.35, .55) * g(t - .58, .20) + .0050 * (g(np.abs(an + 1.25) - .45, .30)) * g(t - .48, .22) - .0046 * g(an - .30, .20) * ss(.30, .42, t) * ss(.95, .80, t) - .0042 * g(an - 2.4, .20) * ss(.35, .45, t) * ss(.95, .80, t))          # biceps, triceps, the grooves between
            h += arm * (.0048 * g(t - .16, .11) * (.55 + .45 * np.cos(an * 3 + .6)) - .0050 * g(t - .36 - .05 * np.cos(an * 2), .035))                                         # three deltoid heads
        else: h += arm * (.0042 * g(an - .35, .55) * g(t - .20, .15) + .0036 * g(an - 2.0, .5) * g(t - .24, .15) - .0034 * g(an - 1.15, .20) * ss(.03, .12, t) * ss(.70, .45, t)) + arm * .0020 * g(np.abs(an - 1.5) - .22, .08) * ss(.55, .75, t)          # forearm, wrist tendons
    return h
def corset(P):
    x, y, z = P.T; ax = np.abs(x); ang = np.arctan2(x, -(y + .01)); f = y < 0; h = .0055 * np.exp(-((ax - .074) / .046) ** 4 - ((z - 1.372) / .036) ** 4) * f; h -= .0060 * g(x, .012) * ss(1.29, 1.36, z) * f                        # cups
    h -= .0026 * g(z - 1.322 - .10 * np.abs(ax - .07), .0055) * (ax < .15) * f; pan = np.abs(((np.abs(ang) * 2.6) % 1) - .5); h += .0022 * np.sin(z * 175 + 2.0 * np.sin(ang * 5)) * ss(.05, .25, pan) * ss(1.31, 1.27, z) * ss(1.20, 1.215, z); return h + .0018 * np.sin(z * 120 + 9 * ax + (x > 0)) * ss(1.33, 1.36, z) * ~f
def shorts(P):
    x, y, z = P.T; ax = np.abs(x); r = np.hypot(ax - .03, z - .85); a = np.arctan2(ax - .02, z - .815); s_ = np.where(x > 0, 1., 0.); h = .0040 * np.sin(a * 21 + 1.3 * s_) * np.exp(-(r / .062) ** 2) * (y < .03)                    # pulls fanning out of the crotch
    h += .0032 * np.sin((z + .30 * ax) * 250 + 2 * s_ + 6 * y) * ss(.085, .13, ax) * ss(.985, .960, z); h += .0030 * np.sin((z - .55 * ax) * 210 + s_) * (y > .02) * ss(.02, .05, ax) * ss(.10, .07, ax) * ss(.90, .87, z); h -= .0055 * g(x, .008) * (y > .03) * ss(.99, .96, z); return h
def sculpt(o, T, J):
    me = o.data; n = len(me.vertices); P = np.zeros(n * 3); me.vertices.foreach_get("co", P); P = P.reshape(-1, 3); N = np.zeros(n * 3); me.vertices.foreach_get("normal", N); N = N.reshape(-1, 3); tg = np.zeros(len(me.polygons), int); me.attributes["tag"].data.foreach_get("value", tg); vt = np.zeros(n, int); bd = np.zeros(n)
    for p, t in zip(me.polygons, tg): vt[list(p.vertices)] = t
    ec = {}
    for p in me.polygons:
        for e in p.edge_keys: ec[e] = ec.get(e, 0) + 1
    for e, c in ec.items():
        if c == 1: bd[list(e)] = 1                                                             # rims stay put
    h = np.where(vt == T["skin"], 1.6 * muscles(P, J), np.where(vt == T["top"], corset(P), np.where(vt == T["shorts"], shorts(P), 0))) * (1 - bd); me.vertices.foreach_set("co", (P + N * h[:, None]).ravel()); me.update()

"""MakeHuman HM08 base mesh + target loader (CC0 1.0, github.com/makehumancommunity/mpfb2, src/mpfb/data)."""
import gzip
import json
import os
import numpy as np

DATA = os.environ.get("MPFB_DATA", "/tmp/mpfb2/src/mpfb/data")


def to_bl(a):
    a = np.asarray(a, float)
    return np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1) * 0.1


def load_base():
    V, VT, F, FT, G = [], [], [], [], []
    cur = None
    with open(os.path.join(DATA, "3dobjs", "base.obj")) as fh:
        for l in fh:
            p = l.split()
            if not p:
                continue
            if p[0] == "v":
                V.append([float(x) for x in p[1:4]])
            elif p[0] == "vt":
                VT.append([float(x) for x in p[1:3]])
            elif p[0] == "g":
                cur = p[1]
            elif p[0] == "f":
                c = [x.split("/") for x in p[1:]]
                F.append([int(x[0]) - 1 for x in c])
                FT.append([int(x[1]) - 1 for x in c])
                G.append(cur)
    return to_bl(V), np.array(VT), np.array(F), np.array(FT), np.array(G)


def target(name, n=19158):
    path = os.path.join(DATA, "targets", name + ".target.gz")
    d = np.zeros((n, 3))
    if not os.path.exists(path):
        print(f"WARN missing target: {name}")
        return to_bl(d)
    with gzip.open(path, "rt") as f:
        for l in f:
            if l[0] in "#\n" or l.startswith('"'):
                continue
            p = l.split()
            if len(p) == 4:
                d[int(p[0])] = [float(x) for x in p[1:]]
    return to_bl(d)


def rig(name="game_engine"):
    r = json.load(open(os.path.join(DATA, "rigs", "standard", "rig.%s.json" % name)))
    w = json.load(open(os.path.join(DATA, "rigs", "standard", "weights.%s.json" % name)))["weights"]
    return r.get("bones", r), w

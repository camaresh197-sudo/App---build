"""Two rows of separate teeth in their gums, for a head whose lips part at height SEAM.  build(SEAM, front) -> upper, lower: (points, faces, uvs)
front = y of the outer face of the upper front teeth. Texture: left half = tooth (gum end below, biting edge above), right half = gum."""
import numpy as np

# width, height, depth (metres), from the middle outwards; a bite edge is thin at the front and broad at the back
UPPER = [(.0085, .0100, .0052, .30), (.0067, .0088, .0048, .32), (.0077, .0100, .0060, .45), (.0070, .0084, .0078, .80), (.0068, .0078, .0080, .85), (.0098, .0074, .0100, .92), (.0092, .0070, .0100, .92)]
LOWER = [(.0054, .0088, .0046, .32), (.0060, .0090, .0048, .34), (.0069, .0100, .0058, .45), (.0070, .0086, .0072, .80), (.0072, .0080, .0076, .85), (.0106, .0074, .0098, .92), (.0100, .0070, .0098, .92)]
NU, NV = 12, 8; LEVEL = [0, .2, .42, .62, .78, .90, .97, 1.0]


def arch(half, deep, front, n=400):
    """the curve the teeth stand on, by length from the middle"""
    t = np.linspace(0, np.radians(88), n); c = np.stack([half * np.sin(t) ** .94, front + deep * (1 - np.cos(t))], 1); return np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))], c


def row(teeth, curve, edge, down, gum):
    """down = -1: teeth hang (upper), +1: they stand (lower)"""
    L, C = curve; P, F, UV = [], [], []; rng = np.random.default_rng(5); d = np.gradient(C, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True)
    for sx in (1, -1):
        s = 0.0
        for i, (w, h, dp, thick) in enumerate(teeth):
            m = s + w / 2; s += w * .985; c = np.array([np.interp(m, L, C[:, k]) for k in (0, 1)]); t = np.array([np.interp(m, L, d[:, k]) for k in (0, 1)]); t /= np.linalg.norm(t); n = np.array([t[1], -t[0]]); e = edge - down * (.00035 if i == 1 else .0 if i < 3 else .0004 * (i - 2)) + rng.normal(0, .00008); b = len(P); lean = rng.normal(0, .010)
            for j in range(NV):                                                 # from the gum (0) to the biting edge (1)
                v = LEVEL[j]; z = e - down * h * 1.06 * (1 - v); wide = w * .5 * (.84 + .16 * np.sin(np.pi * min(v * .75 + .05, .5))) * (1 - (.05 if i > 2 else .10 * (i == 2) * 2) * max(v - .72, 0) / .28) * .985; deep = dp * .5 * ((1 - v) + v * thick)
                wide *= (1, .965, .82)[max(0, j - NV + 3)]; deep *= (1, .92, .62)[max(0, j - NV + 3)]
                for a in range(NU): q = 2 * np.pi * a / NU; cs, sn = np.cos(q), np.sin(q); u = np.sign(cs) * abs(cs) ** .62 * wide; o = np.sign(sn) * abs(sn) ** .70 * deep; bulge = .0005 * np.sin(np.pi * v); o = o + (bulge if sn > 0 else 0) - dp * .5 * (1 if thick > .6 else .72) ; p = c + t * (u + lean * (z - e)) + n * o; P.append((sx * p[0], p[1], z)); UV.append((.05 + .40 * (a / NU), .04 + .92 * v))
            for j in range(NV - 1):
                for a in range(NU): q = [b + j * NU + a, b + j * NU + (a + 1) % NU, b + (j + 1) * NU + (a + 1) % NU, b + (j + 1) * NU + a]; F.append(q if (sx > 0) == (down > 0) else q[::-1])
            k = [b + (NV - 1) * NU + a for a in range(NU)]; F.append(k if (sx > 0) == (down > 0) else k[::-1])
    # gum: a band round the whole arch, scalloped between the teeth
    full = L[-1] * .985; S = np.linspace(-full, full, 121); mids = np.cumsum([0] + [w * .985 for w, *_ in teeth]); b = len(P); prof = [(.0016, .0052), (.0010, .0024), (.0002, .0008), (-.0004, .0), (-.0040, -.0004), (-.0092, .0012), (-.0104, .0060)]
    for s in S:
        a = abs(s); c = np.array([np.interp(a, L, C[:, k]) for k in (0, 1)]); t = np.array([np.interp(a, L, d[:, k]) for k in (0, 1)]); t /= np.linalg.norm(t); n = np.array([t[1], -t[0]]); i = min(np.searchsorted(mids, a, "right") - 1, len(teeth) - 1); f = (a - mids[i]) / (teeth[i][0] * .985); h = teeth[i][1]; line = edge - down * (h * .93 - .0018 * abs(2 * np.clip(f, 0, 1) - 1) ** 2.2)
        for o, up in prof: p = c + n * (o - .0001); P.append((np.sign(s) * p[0], p[1], line - down * up)); UV.append((.55 + .40 * (s / full * .5 + .5), .5 + up * 40))
    m = len(prof)
    for i in range(len(S) - 1):
        for j in range(m - 1): q = [b + i * m + j, b + (i + 1) * m + j, b + (i + 1) * m + j + 1, b + i * m + j + 1]; F.append(q if down < 0 else q[::-1])
    return np.array(P), F, [UV[i] for f in F for i in f]


def build(SEAM, front):
    return row(UPPER, arch(.0290, .0410, front), SEAM - .0016, -1, 0), row(LOWER, arch(.0268, .0385, front + .0026), SEAM - .0004, 1, 0)


def paint(n=128):
    """float rgba, first row = bottom"""
    v = np.linspace(0, 1, n)[:, None, None]; tooth = np.array([.80, .70, .54]) * (1 - v) + np.array([.86, .82, .74]) * v; tooth = np.repeat(tooth, n // 2, 1); gum = np.repeat(np.array([[[.62, .27, .25]]]) * (.80 + .35 * np.sin(v * np.pi)), n // 2, 1); im = np.concatenate([tooth, gum], 1); return np.concatenate([np.clip(im, 0, 1), np.ones((n, n, 1))], 2)

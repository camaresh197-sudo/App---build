"""The nose is the base head's own (clean tip, ala and nostrils) bent smoothly onto the traced landmarks, instead of the point-by-point solve."""
import numpy as np
import trace as tr

CENTRE, RADII = np.array([0, -.178, 1.6125]), np.array([.028, .027, .0235])      # base-head metres: what counts as nose


def reshape(base, S, twin):
    r = np.linalg.norm((base - CENTRE) / RADII, axis=1); w = 1 - np.clip((r - .78) / .40, 0, 1); w = w * w * (3 - 2 * w)
    src, dst = [], []
    for i, (half, y, side) in tr.NOSE.items():
        for j, sx in ((i, 1), (twin[i], -1)):
            src.append(base[j]); dst.append([sx * half * tr.NOSE_WIDTH * tr.PX, tr.py(side), tr.fz(y)])
    ring = np.nonzero((r > 1.18) & (r < 1.55) & (np.abs(base - CENTRE)[:, 2] < .06))[0]; keep = []
    for i in ring:
        if all(np.linalg.norm(base[i] - base[k]) > .009 for k in keep): keep.append(i)
    src = np.array(src + [base[i] for i in keep]); dst = np.array(dst + [S[i] for i in keep]); n = len(src)
    smooth = np.r_[np.full(n - len(keep), 4e-4), np.full(len(keep), 1e-5)]                  # landmarks may be missed a little rather than dent it
    K = -np.linalg.norm(src[:, None] - src[None], axis=2) + np.diag(smooth * 10); P = np.c_[np.ones(n), src]
    A = np.block([[K, P], [P.T, np.zeros((4, 4))]]); c = np.linalg.solve(A, np.r_[dst - src, np.zeros((4, 3))])
    q = np.nonzero(w > 0)[0]; move = -np.linalg.norm(base[q][:, None] - src[None], axis=2) @ c[:n] + np.c_[np.ones(len(q)), base[q]] @ c[n:]
    out = S.copy(); out[q] += w[q, None] * (base[q] + move - S[q])
    print("nose points", len(q), "controls", n)
    return out

"""python3 tools/boss_choreo_audit.py LOG.json [--from S --to S]: reads tools/boss_choreo_log.py output. Per singer, one line per stretch of one clip:
start s, beat (whole = on the beat), length in beats, clip, how far into the clip it got, foot slide (cm/s of the planted foot, giant metres / 2.8), hand speed, hits = beat phase of the
hands' and hips' strongest stops (0 = on the beat, .5 = off), and flags. Then the summary."""
import json, sys, argparse, numpy as np
ap = argparse.ArgumentParser(); ap.add_argument("log"); ap.add_argument("--from", dest="a", type=float, default=-1); ap.add_argument("--to", type=float, default=90); A = ap.parse_args()
D = json.load(open(A.log)); F = D["f"]; T = np.array([f[0] for f in F]); B = .42; S = 2.8; dt = np.median(np.diff(T))
def phase(v, t):
    """weighted circular mean of the beat phase at the speed minima that follow fast motion, and how tight it is (1 = all alike)"""
    a = []; w = []
    for i in range(2, len(v) - 2):
        if v[i] <= v[i - 1] and v[i] < v[i + 1]:
            pk = v[max(0, i - 14):i + 1].max()
            if pk > .6 and v[i] < .5 * pk: a.append(t[i] / B * 2 * np.pi); w.append(pk - v[i])
    if not a: return None
    z = (np.exp(1j * np.array(a)) * w).sum() / np.sum(w); return (np.angle(z) / 2 / np.pi) % 1, abs(z), len(a)
tot = {}
for who, ci in (("J", 1), ("P", 2)):
    C = [f[ci] for f in F]; K = {q: np.array([c["k"].get(q, [0, 0, 0]) for c in C]) for q in C[0]["k"]}; N = np.array([c["n"] for c in C]); an = [c["a"] for c in C]
    sp = {q: np.concatenate([[0], np.linalg.norm(np.diff(K[q], axis=0), axis=1) / dt / S]) for q in K}; rel = {q: np.concatenate([[0], np.linalg.norm(np.diff(K[q] - N, axis=0), axis=1) / dt / S]) for q in K}
    fl = np.median(np.minimum(K["toe.L"][:, 1], K["toe.R"][:, 1])[(T > 0) & (T < 80)]); print(f"\n=== {who}  floor toe {fl:.2f}")
    print("   t     beat  len(b) clip            clip-pos      slide hand  hand-phase     hips-phase    flags"); i = 0; ends = {}
    while i < len(C):
        j = i
        while j + 1 < len(C) and an[j + 1] == an[i] and not (C[j + 1]["p"] < C[j]["p"] - .05 and C[j + 1]["s"] != "" ): j += 1
        if T[j] >= A.a and T[i] <= A.to and C[i]["v"]:
            s = slice(i, j + 1); sl = []; low = []
            for q in "LR":
                h = K["toe." + q][s, 1] - fl; hz = np.concatenate([[0], np.linalg.norm(np.diff(K["toe." + q][s][:, [0, 2]], axis=0), axis=1) / dt / S * 100]); sl += list(hz[(h < .06)]); low.append(h)
            m = np.min(low, axis=0) / S * 100; fg = []
            if m.min() < -4: fg.append(f"foot {m.min():.0f}cm under floor")
            if m.min() > 6: fg.append(f"floats {m.min():.0f}cm")
            jp = rel["hand.L"][i:i + 8].max() if i else 0; jq = rel["hand.R"][i:i + 8].max() if i else 0
            if max(jp, jq) > 9: fg.append(f"start whips {max(jp, jq):.0f} m/s")
            hv = np.maximum(rel["hand.L"][s], rel["hand.R"][s]); st = (hv < .12).mean()
            if st > .45 and j - i > 30: fg.append(f"still {st * 100:.0f}%")
            hp, ip = phase(hv, T[s]), phase(rel["hips"][s] * 3, T[s]); f_ = lambda p: "      -      " if p is None else f"{p[0]:.2f} r{p[1]:.2f} n{p[2]:<3d}"
            print(f"{T[i]:6.2f} {T[i] / B:7.2f} {(T[j] - T[i] + dt) / B:6.2f}  {an[i]:15s} {C[i]['p']:4.2f}-{C[j]['p']:4.2f} {C[i]['mv'] and 'GO' or '  '} {np.mean(sl) if sl else 0:5.0f} {hv.mean():5.2f}  {f_(hp)} {f_(ip)}  {'; '.join(fg)}")
            tot.setdefault(who, {}).setdefault(an[i], 0); tot[who][an[i]] += T[j] - T[i] + dt
        i = j + 1
print("\nseconds per clip"); [print(w, {k: round(v, 1) for k, v in sorted(tot[w].items(), key=lambda q: -q[1])}) for w in tot]
x = np.array([[f[1]["k"]["hips"][0] - f[2]["k"]["hips"][0], f[1]["k"]["hips"][2] - f[2]["k"]["hips"][2]] for f in F]) / S; w = (T > 9) & (T < 84)
print("hips gap m: median %.2f; share of time closer than 1 m: %.0f%%; Patrick in front of Jeff (|x| < .45, nearer the hero): %.1f s" % (np.median(np.hypot(*x[w].T)), 100 * (np.hypot(*x[w].T) < 1).mean(), ((np.abs(x[:, 0]) < .45) & (x[:, 1] < -.15) & w).sum() * dt))

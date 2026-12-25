"""v5 vocals. Same SoulX takes and score as singer.py, but tuned on the waveform itself (PSOLA) instead of a WORLD resynthesis, which buzzed;
then compressed, de-essed and given real doubles, chord harmonies, echo throws and a deep answer you can make out."""
import numpy as np, os, pyworld as pw
from scipy.signal import butter, sosfilt, sosfiltfilt
import singer as G
from singer import LINES, LEAD, WHERE, notes, load, lift, tune, gate, gate_new, world
SR = 44100
_H, _harvest = {}, pw.harvest
def harvest(y, sr, **k):      # the same take is measured several times: once is enough
    q = hash(np.ascontiguousarray(y).tobytes()); _H[q] = _H.get(q) or _harvest(y, sr, **k); return _H[q]
pw.harvest = harvest
def eq(x, kind, f, o=2): return sosfilt(butter(o, f, kind, fs=SR, output="sos"), x)
def psola(y, semi):      # semi: semitones every 5 ms. Pitch moves, throat and breath stay
    y = np.asarray(y, float); n = len(y); f0, t = pw.harvest(y, SR, f0_floor=60, f0_ceil=800, frame_period=5.0)
    semi = np.full(len(f0), float(semi)) if np.ndim(semi) == 0 else np.pad(semi, (0, max(0, len(f0) - len(semi))), mode="edge")[:len(f0)]
    if np.abs(semi).max() < .03: return y.copy()
    F = lambda s: f0[min(len(f0) - 1, int(s / SR / .005 + .5))]; K = lambda s: semi[min(len(semi) - 1, int(s / SR / .005 + .5))]; b = sosfiltfilt(butter(2, 900, "low", fs=SR, output="sos"), y); pol = 1 if (b.clip(0) ** 3).sum() > ((-b).clip(0) ** 3).sum() else -1; b = b * pol
    m, per, s, was = [], [], 0, False
    while s < n:
        f = F(s)
        if f <= 0: m.append(s); per.append(int(.005 * SR)); s += int(.005 * SR); was = False; continue
        T = int(SR / f)
        if was: w = max(2, int(T * .18)); a, z = max(0, s - w), min(n, s + w)
        else: a, z = s, min(n, s + T)
        s = a + int(np.argmax(b[a:z])) if z > a else s
        if m and s <= m[-1]: s = m[-1] + max(1, T // 2)
        m.append(s); per.append(T); s += T; was = True
    m, per = np.array(m), np.array(per); out = np.zeros(n + 4000); wt = np.zeros(n + 4000); q = float(m[0])
    while q < n:
        i = int(np.argmin(np.abs(m[max(0, np.searchsorted(m, q) - 1):np.searchsorted(m, q) + 1] - q))) + max(0, np.searchsorted(m, q) - 1); i = min(i, len(m) - 1); T, c = int(per[i]), int(m[i]); w = .5 - .5 * np.cos(np.pi * np.arange(2 * T) / T); a, z = c - T, c + T; o = int(q) - T; k0 = max(0, -a, -o); k1 = 2 * T - max(0, z - n)
        if k1 > k0: out[o + k0:o + k1] += y[a + k0:a + k1] * w[k0:k1]; wt[o + k0:o + k1] += w[k0:k1]
        q += T / (2 ** (K(q) / 12) if F(q) > 0 else 1)
    return (out / np.maximum(wt, .5))[:n]
def comp(x, thr=-24, ratio=3.2, up=8, a=.004, r=.09):
    e = np.abs(x); h = 32; p = np.maximum.reduceat(e, np.arange(0, len(e), h)); g = np.zeros(len(p)); s = 0.0; ca, cr = np.exp(-h / SR / a), np.exp(-h / SR / r)
    for i, v in enumerate(p): s = max(v, 0) + (s - v) * (ca if v > s else cr); g[i] = s
    d = 20 * np.log10(g + 1e-6); return x * np.interp(np.arange(len(x)), np.arange(len(p)) * h, 10 ** ((np.minimum(0, (thr - d) * (1 - 1 / ratio)) + up) / 20))
def deess(x):
    s = eq(x, "high", 5200, 4); e = np.sqrt(np.maximum(eq(s ** 2, "low", 40, 1), 1e-10)); a = np.sqrt(np.maximum(eq(x ** 2, "low", 8, 1), 1e-10)); return x - s * np.clip(1 - .42 * a / e, 0, .75)
def lead(x):      # clear and close, without the fuzz
    x = eq(x, "high", 115, 3); x = x - .30 * eq(eq(x, "high", 230), "low", 520); x = x + .38 * eq(x, "high", 2600, 1); x = comp(deess(x)); air = eq(np.tanh(6 * eq(x, "high", 4500)), "high", 7500, 3); x = np.tanh(1.25 * x) / 1.25; return x + .035 * air
def fade(z, a=.006, r=.05): return z * np.minimum(1, np.arange(len(z)) / (a * SR)) * np.minimum(1, np.arange(len(z))[::-1] / (r * SR))
def harmony(n, sec, bar, prog, CH):      # semitones that lift every note to the next chord tone at least a third above
    o = []
    for w, p, d, m in notes(n):
        c = CH[prog[(bar + int((p - LEAD) / G.BEAT / 4 + 1e-6)) % len(prog)]] if prog else (); up = [x + 12 * k - m for x in c for k in range(-1, 3) if 3 <= x + 12 * k - m <= 9]; o.append((p, d, min(up) if up else 5))
    return o
CTX = {}
TAKE = {"f3": "sing/v3", "p3": "dbl/p3"}      # the same words and notes sung clearer: the gate chopped "video games and" out of f3, sing/p3 is heard as "potholes"
if os.environ.get("CLEAN"): del TAKE["p3"]      # radio version: that double still has the old words
OPEN = lambda n, y: y      # "Oh wait um" is spoken more than sung: the gate ate it
def one(job):      # everything one sung line needs; returns what to put where
    n, sec, bar = job; out = []; put = lambda *a: out.append(a); T, AT, B, W, KEY, PROGS, CH = (CTX[k] for k in ("T", "AT", "B", "W", "KEY", "PROGS", "CH"))
    if n == "LOW":      # the deep answer
        y = load(f"{W}/sing/c1.wav")[:int((LEAD + 1.6 * G.BEAT) * SR)]; low = comp(np.tanh(1.8 * eq(world(y, .78, tune("c1", y) - 15 + sec, W), "high", 70)), up=4); low = fade(low + .5 * eq(low, "high", 1800, 1)) * .62
        [put("vox", low, T(AT[s], q) - LEAD) for s, q in LOW if KEY.get(s, 0) == sec]; return out
    k = KEY.get(sec, 0); t = T(AT[sec] + bar) - LEAD; y = load(f"{W}/{TAKE.get(n, 'sing/' + n)}.wav"); y = lift(n, y) if n in G.FIX or n in ("c3", "c4", "p3", "f4", "b3", "p4") else y; sh = tune(n, y); gt = OPEN if n == "b5" else gate_new if n in G.FIX else gate
    v = fade(gt(n, lead(psola(y, sh + k)))); put("vox", v * (.97 if n == "i1" else 1.5 if n == "f4" and os.environ.get("CLEAN") else 1), t)
    L = [x for x in notes(n) if x[0]]; ends = [L[i] for i in range(len(L)) if i == len(L) - 1 or L[i + 1][1] - L[i][1] - L[i][2] > .9 * B]      # the last word before a gap is thrown into the echo
    for w, p, d, m in ends: a, z = int((p - .02) * SR), int((p + d + .05) * SR); put("throw", fade(v[a:z], .02, .05), t + a / SR)
    big = sec in ("final", "outro")
    if n[0] in "cfo" or n in ("p2", "v4", "i1"):
        f = f"{W}/dbl/{n}.wav" if n != "f3" else ""; r = load(f) if os.path.exists(f) else y; s2 = tune(n, r)
        for st, pan, g, dt in ((.09, .85, .62, .017), (-.10, -.85, .62, .026)): put("gang", fade(gt(n, eq(psola(r if pan > 0 else y, (s2 if pan > 0 else sh) + k + st), "high", 220))), t + dt, g, pan)
        put("gang", fade(gt(n, eq(world(r, .84, s2 + k - 12, W), "high", 90))), t + .012, .42, 0)
        for src, base, pan in ((y, sh, -.55), (r, s2, .55)) if big else ((r, s2, .4),):
            h = np.zeros(len(base)); [h.__setitem__(slice(int(p / .005), int((p + d) / .005)), u) for p, d, u in harmony(n, sec, bar, PROGS.get(sec), CH)]; h = np.convolve(np.pad(h, 4, "edge"), np.ones(9) / 9, "valid")
            put("harm", fade(gt(n, eq(lead(psola(src, base + k + h + .05 * np.sign(pan))), "high", 260))), t + (.014 if pan > 0 else .022), .62 if big else .40, pan)
    return out
LOW = [("chorus", 4), ("chorus", 30), ("verse", 6), ("drop", 7), ("drop", 15), ("drop", 23), ("drop", 30.25), ("final", 4), ("outro", 15)]
def place(put, **ctx):
    import multiprocessing as mp; CTX.update(ctx)
    with mp.get_context("fork").Pool(4) as P: [put(*a) for r in P.imap(one, WHERE + [("LOW", k, 0) for k in sorted({ctx["KEY"].get(s, 0) for s, _ in LOW})]) for a in r]

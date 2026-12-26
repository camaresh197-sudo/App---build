"""Some "dogs" were recorded with no s (user: "I hear as just dog"). His own s from the first "dogs" of c1 is laid onto the end of each of those."""
import numpy as np
from scipy.signal import butter, sosfiltfilt
from singer import load, notes
SR = 44100; HP = butter(4, 4500, "high", fs=SR, output="sos"); N = 441
db = lambda z: 20 * np.log10(np.sqrt(np.mean(z ** 2)) + 1e-9)
def frames(x, a, z): return np.array([db(x[i:i + N]) for i in range(a, max(a + 1, z - N), N)])
def measure(y, p, d):      # vowel level, loudest s after it (dB re the vowel)
    a = int(p * SR); v = db(y[a:a + int(.6 * d * SR)]); h = sosfiltfilt(HP, y)
    return v, frames(h, a + int(.4 * d * SR), int(min(len(y), (p + d + .2) * SR))).max() - v
def donor():
    y = load("takes/sing.c1.flac"); h = sosfiltfilt(HP, y); w, p, d, m = next(x for x in notes("c1") if x[0] == "dogs"); v = db(y[int(p * SR):int((p + .6 * d) * SR)])
    a = int((p + .4 * d) * SR); f = frames(h, a, int((p + d + .2) * SR)); on = np.where(f > v - 16)[0]
    s = sosfiltfilt(butter(4, 3000, "high", fs=SR, output="sos"), y[a + on[0] * N:a + (on[-1] + 2) * N])
    return s, frames(sosfiltfilt(HP, s), 0, len(s)).max()
def esses(n, y, log=None):
    y = y.copy(); s, top = donor()
    for w, p, d, m in notes(n):
        if w != "dogs": continue
        v, have = measure(y, p, d)
        if have > -15: continue
        a = int(p * SR); f = frames(y, a, int(min(len(y), (p + d + .15) * SR))); at = a + (np.where(f > v - 10)[0][-1] + 1) * N; at = min(at, int((p + d + .03) * SR)) - int((.09 if n == "v4" else .03) * SR)      # v4: the rest gate clipped it ("says chili dog"), so earlier
        g = 10 ** ((v - (2 if n == "v4" else 7) - top) / 20); q = s[:max(0, len(y) - at)] * g; L = len(q); r = int(.03 * SR)
        up = np.minimum(1, np.arange(L) / r); tail = np.clip((L - np.arange(L)) / r, 0, 1)
        y[at:at + L] = y[at:at + L] * (1 - .85 * up * tail) + q * up * tail
        if n == "v4": y[at + r:at + L] = q[r:] * tail[r:]; y[at + L:] = 0      # nothing of the vowel after it
        if log is not None: log.append((n, round(p, 2), round(float(have)), round(float(measure(y, p, d)[1]))))
    return y

def its(y):      # line 14 (user: "It should be It's okay"): he starts the "i" too early and it reads "Oh, it's okay"
    y = y.copy(); a, r = int(.11 * SR), int(.02 * SR); y[:a] = 0; y[a:a + r] *= np.linspace(0, 1, r); return y

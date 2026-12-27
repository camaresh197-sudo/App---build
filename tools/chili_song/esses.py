"""Some "dogs" were recorded with no s (user: "I hear as just dog"). His own s from the first "dogs" of c1 is laid onto the end of each of those."""
import os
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

def its(y):      # line 14 (user: "oots okay"): the take's vowel is an "oo". His "i" from the opening line's "it's" goes in front of the take's own "ts"; ITS=word takes the whole word
    word = os.environ.get("ITS") == "word"; a, z, at = (.72, 1.0, .45) if word else (.74, .87, .33)
    x = load("takes/sing.i1.flac")[int(a * SR):int(z * SR)].copy() * 1.4; r = int(.012 * SR); x[:r] *= np.linspace(0, 1, r); x[-r:] *= np.linspace(1, 0, r)
    y = y.copy(); e = int(at * SR); s = e - len(x); y[:e - r] = 0; y[e - r:e] *= np.linspace(0, 1, r); y[s:e] += x; return y

def mkay(y):      # line 17 (user: "m'mkay, like Mr Mackey"; it "shows as m Kay"): his "em" and the gap after it become one closed-mouth "mm" (the m of his "um") that runs into "kay"
    import pyworld as pw
    x = load("takes/sing.b5.flac")[int(2.40 * SR):int(2.58 * SR)].astype(float); f0, t = pw.harvest(x, SR, f0_floor=120, f0_ceil=600, frame_period=5)
    sp = pw.cheaptrick(x, f0, t, SR); ap = pw.d4c(x, f0, t, SR); a, z = int(1.07 * SR), int(1.29 * SR)
    q = int(1.05 * SR); y = y.copy(); y[q:a] *= np.concatenate([np.linspace(1, 0, 441), np.zeros(a - q - 441)]); n = (z - a) * 200 // SR + 2; k = len(sp) // 2
    h = pw.synthesize(440 * 2 ** ((np.interp(np.arange(n) / n, [0, .3, 1], [64.8, 64.3, 63.5]) - 69) / 12)      # shape from the user's "mkay" clip: low mm, sagging a little, .22 s, a short stop, "kay" about six semitones up
        , np.tile(np.median(sp[k - 6:k + 6], 0), (n, 1)), np.tile(np.median(ap[k - 6:k + 6], 0), (n, 1)), SR, 5)[:z - a]
    r, o = int(.02 * SR), int(.008 * SR); e = np.ones(z - a); e[:r] = np.linspace(0, 1, r); e[-o:] = np.linspace(1, 0, o); h *= 10 ** ((-20 - db(h)) / 20) * np.linspace(.85, 1.2, z - a)
    y = y.copy(); y[a:z] = y[a:z] * (1 - e) + h * e; return y

def umm(v):      # line 18 (user: "like this", with a clip; then "You changed the voice"): his sung line, pitch and sound untouched, only cut and spaced like the clip
    def cut(a, z, lv=0):
        p = v[int(a * SR):int(z * SR)].copy(); r = int(.02 * SR); p[:r] *= np.linspace(0, 1, r); p[-r:] *= np.linspace(1, 0, r); return p * 10 ** (lv / 20)
    def join(*ps, r=int(.03 * SR)):
        o = ps[0]
        for p in ps[1:]: o = np.r_[o[:-r], o[-r:] * np.linspace(1, 0, r) + p[:r] * np.linspace(0, 1, r), p[r:]]
        return o
    # times from the second clip (user: "Like this instead"): "Oh" .46 s, "wait" .66 s, a long pause, "uhhm" .75 s
    oh = join(cut(.28, .54), cut(.40, .66)); wait = join(cut(.64, 1.24), cut(1.94, 2.08))
    import pyworld as pw      # "why is ummm said so weird?": repeating bits of it stuttered, so the vowel is drawn out as one sound, on one note
    x = v[int(2.06 * SR):int(2.62 * SR)].astype(float); f0, t = pw.harvest(x, SR, f0_floor=100, f0_ceil=500, frame_period=5); sp = pw.cheaptrick(x, f0, t, SR); ap = pw.d4c(x, f0, t, SR)
    n = len(f0); i = np.round(np.r_[np.arange(0, 16), np.linspace(16, 56, 80), np.arange(57, n)]).astype(int); g = np.where(f0[i] > 0, np.median(f0[16:56][f0[16:56] > 0]), 0)
    um = pw.synthesize(g, np.ascontiguousarray(sp[i]), np.ascontiguousarray(ap[i]), SR, 5); um *= 10 ** ((db(x) - db(um)) / 20); r = int(.03 * SR); um[:r] *= np.linspace(0, 1, r); um[-r * 3:] *= np.linspace(1, 0, r * 3)
    out = np.zeros(int(3.2 * SR))
    for p, at in ((oh, .20), (wait, .68), (um, 2.20)): a = int(at * SR); out[a:a + len(p)] += p
    return out

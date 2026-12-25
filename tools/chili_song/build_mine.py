"""Chili dog guy's song, the backing track: 128 BPM, G minor, 62 bars. Synths are made here; guiro, cowbell, congas, piano, strings and cymbals are VSCO 2 CE (CC0) through ../title/sampler.py.
The hook is the user's own way of saying it: CHI jumps to Bb4, "-li dogs" falls away; beats 0, 2 | cha 3.5 4 4.5 CHI 5 | a low answer on 7.
  python3 build_beat.py OUTDIR [WORK]     -> chili_beat.wav, and with WORK/sing/*.wav (singer.py, soulx_meta_chili.py) chili_song.wav. The user's own voice is never in it (their rule)."""
import sys, os, glob, numpy as np, soundfile as sf
from numba import njit
from scipy.signal import butter, sosfilt, fftconvolve, resample_poly
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../title")); import sampler as S
SR = 44100; BPM = 128.0; B = 60 / BPM; R = np.random.default_rng(7); OUT = sys.argv[1]; VOX = sys.argv[2] if len(sys.argv) > 2 else None
# sections, first bar of each
SEC = [("intro", 4), ("chorus", 8), ("verse", 8), ("poke", 8), ("drop", 8), ("ballad", 8), ("awkward", 2), ("build", 4), ("final", 8), ("outro", 4)]
AT = {}; _b = 0
for _n, _l in SEC: AT[_n] = _b; _b += _l
BARS = _b; N = int((BARS * 4 * B + 3) * SR); T = lambda bar, beat=0.0: (bar * 4 + beat) * B
hz = lambda m: 440 * 2 ** ((np.asarray(m, float) - 69) / 12)
bus = {k: np.zeros((2, N), np.float32) for k in ("kick", "drum", "perc", "bass", "acid", "stab", "lead", "chip", "band", "fx", "vox", "gang", "arp")}
MUTE = False
def put(b, y, t, g=1.0, pan=0.0):
    if MUTE: return      # still drawn, so the random numbers after it stay the same
    y = np.asarray(y); y = np.stack([y, y]) if y.ndim == 1 else y; i = int(t * SR)
    if i < 0: y = y[:, -i:]; i = 0
    n = min(y.shape[1], N - i)
    if n > 0: bus[b][0, i:i + n] += y[0, :n] * g * min(1, 1 - pan); bus[b][1, i:i + n] += y[1, :n] * g * min(1, 1 + pan)
@njit(cache=True)
def svf(x, fc, q, sr, mode):      # state-variable filter whose cutoff may move every sample; 0 low, 1 band, 2 high
    y = np.zeros_like(x); a = b = 0.0
    for i in range(len(x)):
        g = np.tan(np.pi * min(fc[i], sr * .45) / sr); k = 1 / q; c = 1 / (1 + g * (g + k)); v3 = x[i] - b; v1 = c * a + g * c * v3; v2 = b + g * c * a + g * g * c * v3
        a = np.tanh(2 * v1 - a) if mode == 0 and q > 3 else 2 * v1 - a; b = 2 * v2 - b; y[i] = v2 if mode == 0 else (v1 * k if mode == 1 else x[i] - k * v1 - v2)
    return y
def saw(f, n, ph=0.0):
    f = np.broadcast_to(np.asarray(f, float), (n,)); d = f / SR; p = (ph + np.cumsum(d)) % 1; y = 2 * p - 1; a = p < d; y[a] -= -(p[a] / d[a] - 1) ** 2; a = p > 1 - d; y[a] -= ((p[a] - 1) / d[a] + 1) ** 2; return y
def pulse(f, n, w=.25): return (saw(f, n) - saw(f, n, w)) * .5
def adsr(n, a, d, s, r):
    t = np.arange(n) / SR; L = n / SR; e = np.minimum(t / max(a, 1e-4), 1) * (s + (1 - s) * np.exp(-np.maximum(t - a, 0) / d)); return e * np.clip((L - t) / max(r, 1e-4), 0, 1)
def flt(x, lo=None, hi=None, o=2):
    if lo: x = sosfilt(butter(o, lo, "high", fs=SR, output="sos"), x)
    if hi: x = sosfilt(butter(o, hi, "low", fs=SR, output="sos"), x)
    return x
nz = lambda n: R.standard_normal(n) * .3
# ------------------------------------------------ drums
def mk_kick():
    n = int(.42 * SR); t = np.arange(n) / SR; f = 49 + 210 * np.exp(-t / .018) + 60 * np.exp(-t / .05); y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .20) * np.clip((.42 - t) / .06, 0, 1)
    return np.tanh(2.6 * y) * .85 + flt(nz(n), 2500) * np.exp(-t / .004) * .5
def mk_clap():
    n = int(.32 * SR); t = np.arange(n) / SR; e = sum(np.where(t >= o, np.exp(-(t - o) / .006), 0) for o in (0, .011, .021)) * .7 + np.where(t > .029, np.exp(-(t - .029) / .075), 0)
    body = np.sin(2 * np.pi * np.cumsum(120 + 130 * np.exp(-t / .02)) / SR) * np.exp(-t / .045) * .55
    return np.stack([flt(nz(n), 850, 7500) * e + body for _ in "lr"]) * 1.7
def mk_hat(d):
    n = int((d * 5 + .01) * SR); t = np.arange(n) / SR; y = sum(np.sign(np.sin(2 * np.pi * f * t + p)) for p, f in enumerate((3170, 4210, 5330, 6470, 7110, 8930))) * .07 + nz(n) * .8; return flt(y, 7200, o=4) * np.exp(-t / d) * np.clip((n / SR - t) / .01, 0, 1)
KICK, CLAP, HC, HO = mk_kick(), mk_clap(), mk_hat(.022), mk_hat(.085); kicks = []
def mk_ride():
    n = int(.16 * SR); t = np.arange(n) / SR; y = sum(np.sign(np.sin(2 * np.pi * f * t)) for f in (5230, 6890, 8140, 9710)) * .12 + nz(n) * .55
    return flt(y, 5200, o=4) * np.exp(-t / .035) * np.clip(t / .002, 0, 1)
RIDE = mk_ride()
def smp(n):
    y, sr = sf.read(f"{S.V}/Percussion/{n}", always_2d=True); y = y[:int(3.5 * sr)].T; y = resample_poly(y, SR, sr, axis=1) if sr != SR else y; e = np.abs(y).max(0); i = max(0, int(np.argmax(e > e.max() * .12)) - 60); y = y[:, i:] / e.max(); y = np.vstack([y, y]) if len(y) == 1 else y; y[:, -400:] *= np.linspace(1, 0, 400); return y
COW = [smp(f"Cowbell1_Hit_v{v}_rr{r}_Sum.wav") for v in (3, 4) for r in (1, 2)]; GH = [smp(f"Guiro-Hit_v1_rr{r}_Sum.wav") for r in (1, 2)]; GF = smp("Guiro-Fast_v1_Sum.wav"); GS = smp("Guiro-Slow_v1_Sum.wav")
CON = {k: [smp(f"{d}-{h}_v{v}_rr{r}_Sum.wav") for r in (1, 2)] for k, (d, h, v) in {"q": ("Quinto", "HitN", 3), "c": ("Conga", "HitN", 2), "t": ("Tumba", "HitN", 3), "x": ("Conga", "Tap1", 1)}.items()}
CRASH = smp(sorted(os.path.basename(f) for f in glob.glob(S.V + "/Percussion/cymbal-crash1*"))[-1]); TAMB = [smp(f"Tamb1-Hit_v2_rr{r}_Sum.wav") for r in (1, 2)]
def kick(t, g=1.0): put("kick", KICK, t, g); kicks.append((t, g))
def cha(t, g=1.0):      # cha cha cha: cowbell + guiro on three eighths
    for i in range(3): put("perc", COW[(i + 1) % 4], t + i * B / 2, .42 * g, .15); put("perc", (GH[0], GH[1], GF[:, :int(.22 * SR)])[i], t + i * B / 2, .55 * g, -.35)
def fill(b0, beat):
    run = [("t", .6), ("c", .5), ("q", .6), ("x", .45), ("t", .55), ("c", .6), ("q", .65), ("x", .55)]
    for i, (k, g) in enumerate(run):
        t = T(b0, beat) + i * B / 8
        put("perc", CON[k][i % 2], t, g * .8, (.4, -.4, .25, -.25, .4, -.4, .25, -.25)[i])
        if i >= 4: put("drum", CLAP, t, .25 + .3 * (i - 4) / 3)
def groove(b0, b1, lvl=2, hole=()):      # lvl 1 = kick, hat, guiro; 2 = + clap, open hat, congas; 3 = + sixteenths, tambourine. hole = beats (from b0) with nothing in them
    out = lambda x: any(a <= x < b for a, b in hole)
    for q in range((b1 - b0) * 16):
        x = q / 4; t = T(b0, x) + (.012 * B * 2 if q % 2 else 0); p = q % 16
        if out(x): continue
        if q % 4 == 0: kick(T(b0, x))
        put("drum", HC, t, (.34 if q % 4 == 0 else .22) * R.uniform(.8, 1.1) * (1 if lvl > 2 or q % 2 == 0 else .55), .2)
        if lvl > 1 and q % 4 == 2: put("drum", HO, t, .40, -.1)
        if lvl > 1 and q % 8 == 4: put("drum", CLAP, t, .62)
        if lvl > 2 and q % 4 == 2: put("perc", TAMB[q // 4 % 2], t, .16, .4)
        if lvl > 2 and q % 2 == 0: put("drum", RIDE, t, (.20 if q % 4 == 0 else .12) * R.uniform(.85, 1.1), .35)
        if p in (4, 12): put("perc", GF[:, :int(.19 * SR)], t, .34, -.45)
        elif p in (6, 14, 0, 8): put("perc", GH[p // 2 % 2], t, .26, -.45)
        if lvl > 1:      # tumbao
            k = {0: ("x", .3), 3: ("x", .3), 4: ("q", .5), 7: ("x", .25), 10: ("c", .5), 11: ("x", .2), 12: ("q", .32), 14: ("t", .62), 15: ("t", .45)}.get(p)
            if k: put("perc", CON[k[0]][q % 2], t, k[1] * .62, {"q": .35, "c": .1, "t": -.2, "x": .3}[k[0]])
# ------------------------------------------------ synths
def donk(m, d, g=1.0):      # the rubber pipe of bounce techno: FM knock over a sub
    n = int((d + .05) * SR); t = np.arange(n) / SR; f = hz(m); mod = np.sin(2 * np.pi * f * 2 * t) * (5.5 * np.exp(-t / .035) + .5); y = np.sin(2 * np.pi * f * 2 * t + mod) * np.exp(-t / .13) * .55 + np.tanh(1.8 * np.sin(2 * np.pi * f * t + .4 * mod)) * .75 * adsr(n, .003, .4, .6, .04); return y * np.clip((n / SR - t) / .03, 0, 1) * g
def acid(b0, bars, notes, lo=250, hi=2600, q=9, g=.5, hole=()):      # notes: 16 x (semitone from G2 or None, accent, slide)
    n = int(bars * 4 * B * SR); f = np.zeros(n); amp = np.zeros(n); fc = np.zeros(n); step = B / 4 * SR; last = 43
    for i in range(bars * 16):
        a, b = int(i * step), int((i + 1) * step); m, ac, sl = notes[i % len(notes)]; tt = np.arange(b - a) / SR; sweep = lo + (hi - lo) * (.5 - .5 * np.cos(2 * np.pi * i / (bars * 16))) * .5 if g else 0
        if m is None or any(x <= i / 4 < y for x, y in hole): f[a:b] = hz(last); fc[a:b] = lo; continue
        m += 43; f[a:b] = hz(m) if not sl else hz(last + (m - last) * np.minimum(tt / .05, 1)); amp[a:b] = (1.0 if ac else .72) * (1 if sl else np.minimum(tt / .003, 1)) * np.clip((len(tt) / SR - tt) / .012, 0, 1) ** (0 if notes[(i + 1) % len(notes)][2] else 1); fc[a:b] = sweep + (hi if ac else hi * .55) * np.exp(-tt / (.10 if ac else .06)); last = m
    y = svf(saw(f, n) * .7, np.clip(fc, 80, 9000), float(q), SR, 0); y = np.tanh(2.4 * svf(y, np.clip(fc * 1.6, 80, 14000), .8, SR, 0)) * amp; put("acid", y, T(b0), g)
def stab(ch, d, t, g=1.0, bright=4200):      # rave chord
    n = int((d + .12) * SR); y = np.zeros((2, n)); e = adsr(n, .003, .16, .45, .12); fc = 500 + bright * np.exp(-np.arange(n) / SR / .14)
    for m in ch:
        for i, dt in enumerate((-.13, -.05, .04, .12)): y[i % 2] += saw(hz(m + dt), n, R.random()) * .16
    put("stab", np.stack([svf(c, fc, 1.6, SR, 0) for c in y]) * e, t, g)
def hoover(m, d, t, g=1.0):
    n = int(d * SR); tt = np.arange(n) / SR; p = m + (-9) * np.exp(-tt / .035) + .12 * np.sin(2 * np.pi * 5.5 * tt); y = np.zeros((2, n))
    for o, a in ((0, .3), (-12, .3), (12, .14)):
        for i, dt in enumerate((-.22, .17)): y[i] += a * (saw(hz(p + o + dt), n, R.random()) + pulse(hz(p + o - dt), n, .5 + .35 * np.sin(2 * np.pi * 1.1 * tt).mean()))
    put("stab", np.tanh(1.3 * np.stack([flt(c, 180, 7000) for c in y])) * adsr(n, .006, .5, .8, .05), t, g)
def chip(m, d, t, g=.2, w=.25, pan=0.0, vib=0.0):
    n = int(d * SR); tt = np.arange(n) / SR; y = pulse(hz(m + vib * np.sin(2 * np.pi * 6 * tt) * np.clip(tt / .15 - 1, 0, 1)), n, w); put("chip", np.round(y * 7) / 7 * adsr(n, .001, .15, .55, .01), t, g, pan)
VOW = {"i": (330, 2250, 3000), "I": (420, 1950, 2700), "o": (680, 1020, 2500), "a": (820, 1350, 2600), "e": (480, 1900, 2600), "u": (340, 900, 2300)}
def talk(seq, t, g=1.0, noise=True):      # talk-box: seq = [(vowel, midi from, midi to, start beat, end beat)]
    L = seq[-1][4] * B + .06; n = int(L * SR); tt = np.arange(n) / SR; p = np.zeros(n); F = np.zeros((3, n)); amp = np.zeros(n)
    for v, m0, m1, a, b in seq:
        i, j = int(a * B * SR), min(n, int(b * B * SR) + int(.05 * SR)); k = np.linspace(0, 1, j - i); p[i:j] = m0 + (m1 - m0) * np.minimum(k * 2.2, 1); F[:, i:j] = np.array(VOW[v])[:, None]; amp[i:j] = np.minimum(np.arange(j - i) / SR / .008, 1) * np.clip((j - i - np.arange(j - i)) / SR / .03, 0, 1)
    sm = np.ones(int(.022 * SR)) / int(.022 * SR); F = np.stack([np.convolve(np.pad(x, len(sm), "edge"), sm, "same")[len(sm):-len(sm)] for x in F]); src = saw(hz(p), n) * .6 + saw(hz(p + .08), n, .3) * .4 + pulse(hz(p), n, .3) * .4
    y = sum(svf(src, f, q, SR, 1) * a for f, q, a in zip(F, (5., 9., 9.), (1.0, 1.15, .7))) + flt(src, 3500) * .06; y = np.tanh(3.0 * y) * amp
    if noise: m = int(.05 * SR); put("lead", flt(nz(m), 2200, 9000) * np.hanning(m), t - .035, g * .8)      # "ch"
    put("lead", y, t, g)
def chili(t, top=70, g=1.0, low=58):      # CHI (up) - li dogs (down)
    talk([("I", top - 4, top, 0, .46), ("i", low + 2, low, .5, .72), ("o", low - 1, low - 5, .75, 1.3)], t, g)
def chili_low(t, g=1.0): talk([("I", 48, 48, 0, .3), ("i", 46, 46, .4, .6), ("o", 43, 40, .75, 1.5)], t, g)
def chas(t, k=3, g=1.0, top=68):
    for i in range(k): talk([("a", top - 2, top, 0, .3)], t + i * B / 2, g * .85)
# ------------------------------------------------ noises
def sizzle(t, d, g=1.0, fade=.4):      # a hot plate: hiss plus thousands of small pops
    n = int(d * SR); y = np.zeros((2, n)); pop = np.exp(-np.arange(260) / 40.) * np.sin(np.arange(260) * .9)
    for c in (0, 1):
        k = np.zeros(n); i = R.integers(0, n, int(d * 95)); k[i] = R.pareto(2.2, len(i)).clip(0, 7) * R.choice([-1, 1], len(i)); y[c] = flt(nz(n), 3800, 12000) * .20 * (1 + .4 * np.sin(np.arange(n) / SR * 2.1 + c)) + fftconvolve(k, pop)[:n] * .10
    tt = np.arange(n) / SR; put("fx", y * np.clip(tt / fade, 0, 1) * np.clip((d - tt) / fade, 0, 1), t, g)
def squirt(t, d=.34, g=1.0):      # a nearly empty mustard bottle
    n = int(d * SR); tt = np.arange(n) / SR; f = 95 + 60 * np.sin(2 * np.pi * 7 * tt) + 25 * R.standard_normal(n // 900 + 2).repeat(900)[:n]; s = np.clip(saw(np.clip(f, 40, 300), n), -.2, 1); y = svf(s * .8 + nz(n) * (s > 0) * 1.4, 700 + 900 * tt / d, 3., SR, 1); put("fx", np.tanh(5 * y) * adsr(n, .01, 1, 1, .04), t, g)
def riser(t, d, g=1.0):
    n = int(d * SR); k = np.linspace(0, 1, n); y = svf(nz(n), 400 * 22 ** k, 2.5, SR, 1) * 2.4 + saw(hz(55 + 24 * k ** 1.5), n) * .16 * k; put("fx", y * k ** 1.6 * np.clip((1 - k) * 60, 0, 1), t, g)
def impact(t, g=1.0): n = int(1.6 * SR); tt = np.arange(n) / SR; put("fx", np.sin(2 * np.pi * np.cumsum(34 + 60 * np.exp(-tt / .12)) / SR) * np.exp(-tt / .5), t, .7 * g); put("drum", CRASH, t, .5 * g)
def blip(t, ms, st=.0625, g=.2, w=.5): [chip(m, st * B * 1.1, t + i * st * B, g, w) for i, m in enumerate(ms)]
def tapestop(b, t0, d):      # whatever is on this bus slows down and dies
    i, n = int(t0 * SR), int(d * SR); k = np.linspace(0, 1, n); pos = np.cumsum((1 - k) ** 1.2)
    for c in (0, 1): x = bus[b][c, i:i + n].copy(); bus[b][c, i:i + n] = np.interp(pos, np.arange(n), x) * (1 - k ** 4)
def crickets(t, d, g=1.0):
    n = int(d * SR); tt = np.arange(n) / SR
    for f, o, p in ((4350, 0, -.5), (4720, .37, .6)): e = np.maximum(0, np.sin(2 * np.pi * 27 * tt)) ** 2 * (((tt + o) % .86) < .30); put("fx", np.sin(2 * np.pi * f * tt) * e * .10, t, g, p)
# ------------------------------------------------ harmony
CH = {"Gm": (55, 58, 62, 67), "Eb": (55, 58, 63, 67), "F": (53, 57, 60, 65), "Bb": (53, 58, 62, 65), "Cm": (55, 60, 63, 67), "D": (54, 57, 62, 66)}; RT = {"Gm": 31, "Eb": 39 - 12, "F": 29, "Bb": 34, "Cm": 36, "D": 38 - 12}
PROG = ["Gm", "Gm", "Eb", "F", "Gm", "Gm", "Eb", "F"]
def bassline(b0, prog, hole=()):
    for i, c in enumerate(prog):
        for q, o in ((.5, 12), (1.5, 12), (2.5, 12), (2.75, 24), (3.5, 12), (3.75, 19)):
            if not any(a <= i * 4 + q < b for a, b in hole): put("bass", donk(RT[c] + o, .19 if q % .5 else .23), T(b0 + i, q), .62 if o == 12 else .42)
        if not any(a <= i * 4 + 1 < b for a, b in hole): subnote(T(b0 + i), RT[c])
def stabs(b0, prog, pat=(0, .75, 1.5, 2.5, 3.25), g=.5, hole=()):
    for i, c in enumerate(prog):
        for q in pat:
            if not any(a <= i * 4 + q < b for a, b in hole): stab(CH[c], .15, T(b0 + i, q), g)
def supers(b0, prog, g=.30):      # wide sustained chords, pumped by the kick
    for i, c in enumerate(prog):
        n = int(4 * B * SR); y = np.zeros((2, n))
        for m in CH[c] + (CH[c][0] + 12, CH[c][2] + 24):
            for k in range(6): y[k % 2] += saw(hz(m + (-.18, .17, -.08, .1, -.02, .03)[k]), n, R.random()) * .10
        put("stab", np.stack([flt(z, 220, 6500) for z in y]) * adsr(n, .01, 9, 1, .02), T(b0 + i), g)
AC = [(0, 1, 0), (0, 0, 0), (12, 0, 0), (0, 0, 0), (3, 1, 0), (None, 0, 0), (0, 0, 0), (10, 0, 1), (12, 1, 0), (0, 0, 0), (None, 0, 0), (0, 0, 0), (5, 1, 0), (6, 0, 1), (3, 0, 0), (-2, 0, 0)]
def subnote(t, m, d=4 * B, g=.42):
    n = int(d * SR); tt = np.arange(n) / SR; f = float(hz(m))
    y = (np.sin(2 * np.pi * f * tt) + .25 * np.sin(2 * np.pi * 2 * f * tt)) * adsr(n, .02, .3, .9, .06)
    put("bass", y * g, t)
def pluck(t, m, d, g=1.0, pan=0.0, bright=3600):
    n = int((d + .09) * SR); tt = np.arange(n) / SR; f = float(hz(m))
    y = saw(f, n) * .55 + pulse(f * 1.004, n, .35) * .40
    fc = 320 + bright * np.exp(-tt / .05) + 180
    z = svf(y, fc, 2.4, SR, 0) * np.exp(-tt / (.14 + d * .5)) * adsr(n, .002, .07, .32, .05)
    put("arp", z * g, t, 1.0, pan)
def arp(b0, prog, g=.24, octv=12, pat=(0, 1, 2, 3, 2, 1, 2, 3)):
    for i, c in enumerate(prog):
        ch = CH[c]
        for q in range(16):
            m = ch[pat[q % len(pat)] % len(ch)] + octv + 12 * ((q // 8) % 2)
            pluck(T(b0 + i, q / 4), m, B / 4 * .88, g * (1.0 if q % 4 == 0 else .78), (-.55, .55)[q % 2])
def leadnote(t, m, d, g=.5, pan=0.0):
    n = int((d + .10) * SR); tt = np.arange(n) / SR; f = float(hz(m)); y = np.zeros(n)
    for dt in (-.12, 0.0, .12): y += saw(f * 2 ** (dt / 12), n, R.random()) * .22
    y += pulse(f * .5, n, .5) * .28
    fc = 1000 + 3600 * np.exp(-tt / (.10 + d * .45)) + 400
    z = svf(y, fc, 2.3, SR, 0) * adsr(n, .012, .22, .80, .07)
    put("lead", z * g, t, 1.0, pan)
def hooklead(t, top=74, g=.30):
    for dt, m, d in ((0, top, .46), (.5, top, .22), (.75, top - 4, .95)): leadnote(t + dt * B, m, d * B, g, (-.25, .25)[int(dt * 2) % 2])
def dropmel(b0, chord, g=.44):
    root = {"Gm": 67, "Eb": 63, "F": 65}[chord]
    off = [(0, 0, .45), (.5, 0, .2), (.75, -3, .9), (1.75, -5, .25), (2, -3, .4), (2.5, 0, .4), (3, 5, .4), (3.5, 2, .4)]
    for q, o, d in off: leadnote(T(b0, q), root + o, d * B, g, .18 * np.sin(q * 1.7))
def hook(b0, hits):      # hits: (beat, kind[, top])
    for h in hits:
        t = T(b0, h[0]); k = h[1]; top = h[2] if len(h) > 2 else 70
        if k == "C": chili(t, top)
        elif k == "L": chili_low(t, .95)
        elif k == "h3": chas(t); cha(t)
        elif k == "h2": chas(t, 2); [put("perc", COW[i], t + i * B / 2, .42, .15) for i in (0, 1)]
# ================================================ the song
# intro: the pan heats up. "It's Jake, yum, chili dogs!"
b = AT["intro"]; sizzle(0, T(4) + 1.0, .68); [kick(T(b, q), .62) for q in range(4, 13)]; acid(b + 1, 2, AC, 140, 900, 8, .30); cha(T(b, 11.5), .8); GSd = GS[:, :int(.5 * SR)]; put("perc", GSd, T(b, 3), .5, -.3)
for q in range(8, 12): put("drum", HO, T(b, q + .5), .3)
riser(T(b, 4), 8 * B, .5); blip(T(b, 11.5), (67, 74, 79), .25, .16); MUTE = True; squirt(T(b, 13), .30, .55); hook(b, [(14, "C")]); MUTE = False      # Jake: three notes; yum: mustard; then the first CHI
# chorus. two bars a line
def chorus(b, last):
    hole = [(20, 22), (24, 25.0)] if last == "jeff" else [(28.5, 32)]; impact(T(b)); groove(b, b + 8, 3, hole); bassline(b, PROG, hole); stabs(b, PROG, g=.46, hole=hole); supers(b, PROG, .20)
    hook(b, [(0, "C"), (2, "C"), (4, "L"), (6, "C"), (8, "h3"), (9.5, "C"), (13, "C", 72)])
    blip(T(b, 16), (79, 82, 86, 91), .25, .17); blip(T(b, 17), (86, 91), .25, .17)      # video games
    if last == "jeff": squirt(T(b, 18.0), .26, .6); squirt(T(b, 18.75), .42, .7)      # butt holes
    hook(b, [(22 if last == "jeff" else 20, "C")])
    hooklead(T(b, 0), g=.32); hooklead(T(b, 2), g=.26); hooklead(T(b, 20), g=.26); arp(b, PROG, .22); fill(b, 15)
    if last == "jeff":      # Not Jeff: one beat of disco, then it is ripped off
        for i, m in enumerate((74, 77, 79, 82)): y, p = ORC["vlnS"].note(m, .12, 110); put("band", y, T(b, 24 + i * .25) - p / SR, .55)
        put("fx", flt(nz(int(.2 * SR)), 900, 5000) * np.abs(np.sin(np.linspace(0, 9, int(.2 * SR)))) * 1.2, T(b, 25), .8); hook(b, [(26, "C"), (28, "C"), (30, "L")])
    else: squirt(T(b, 29.75), .26, .6)
import time; t0 = time.time(); ORC = S.orchestra(); chorus(AT["chorus"], "jeff")
# verse: acid and percussion, room for the voice
b = AT["verse"]; put("drum", CRASH, T(b), .35); groove(b, b + 8, 2, [(10, 11), (30, 32)]); acid(b, 8, AC, 220, 2300, 9, .50, [(10, 11), (30, 32)]); bassline(b, ["Gm"] * 6 + ["Eb", "F"], [(10, 11), (30, 32)]); stabs(b + 2, ["Gm", "Gm"], (3.5,), .4); stabs(b + 6, ["Eb", "F"], (0, 1.5), .42)
hook(b, [(0, "C"), (8, "C"), (6, "L"), (20, "C"), (24, "h3"), (25.5, "C"), (28, "C", 72)]); fill(b, 15); blip(T(b, 16), (79, 82, 86, 91), .25, .17); blip(T(b, 17), (91, 86, 91), .25, .16); put("fx", CRASH[:, ::-1][:, -int(2 * B * SR):] * np.linspace(0, 1, int(2 * B * SR)) ** 2, T(b, 30), .5); cha(T(b, 30.5))
# poke: a handheld console joins in (own melody)
b = AT["poke"]; pr = ["Gm", "F", "Eb", "F", "Gm", "Eb", "Cm", "D"]; impact(T(b), .7); groove(b, b + 4, 3, [(6.5, 8)]); groove(b + 4, b + 6, 1); bassline(b, pr[:6], [(6.5, 8)])
for i, c in enumerate(pr):
    for q in range(16):
        if 6.5 <= i * 4 + q / 4 < 8: continue
        chip(CH[c][q % 4] + 12 + 12 * (q // 4 % 2), B / 4 * .9, T(b + i, q / 4), .11, .125, (-.4, .4)[q % 2])
for q, d, m in ((0, .5, 79), (.5, .5, 79), (1, .75, 86), (2, .5, 77), (2.5, .5, 77), (3, .75, 84), (4, .5, 82), (4.5, .5, 81), (5, 1.2, 79)): chip(m, d * B * .92, T(b, q), .20, .25, 0, .25)      # Pokemon! Pokemon! And...
fill(b, 15); fill(b + 6, 15); hook(b, [(8, "h3"), (9.5, "C"), (12, "h2"), (13, "C", 72)]); [squirt(T(b, 16 + q), .16 + .03 * q, .5) for q in (0, 1, 2, 2.5, 3, 3.25, 3.5, 3.75)]; hook(b, [(22, "C")]); stabs(b, pr[:4], (0, 1.5, 3), .34, [(6.5, 8)])
for q in range(32): put("drum", CLAP, T(b + 6, q / 4), .12 + .42 * (q / 32) ** 1.5) if q % (4 if q < 16 else 2 if q < 24 else 1) == 0 and q < 30 else None      # But not Jeff because I'm not gaaay!
for q in range(6): kick(T(b + 6, q), .8)
riser(T(b + 6), 7.6 * B, .8); talk([("e", 62, 74, 0, .8), ("e", 74, 74.6, .8, 2.6), ("i", 74.6, 86, 2.6, 3.5)], T(b + 7), .45, False)
# drop: no words, the hook goes to the hoover
b = AT["drop"]; impact(T(b), 1.2); groove(b, b + 8, 3, [(31, 32)]); bassline(b, PROG, [(31, 32)]); supers(b, PROG, .46); acid(b + 4, 4, AC, 300, 3400, 10, .34, [(15, 16)])
for r in range(4):
    up = 72 if r % 2 else 70
    for q, d, m in ((0, .45, up if r % 2 == 0 else 70), (.5, .2, 58), (.75, .5, 55), (2, .45, 70), (2.5, .2, 58), (2.75, .5, 55), (3.5, .3, 67), (4, .3, 67), (4.5, .3, 67), (5, .45, up), (5.5, .2, 60 if r % 2 else 58), (5.75, .5, 53 if r % 2 else 55)): hoover(m, d * B, T(b + 2 * r, q), .62)
    cha(T(b + 2 * r, 3.5)); hook(b + 2 * r, [(7, "L")])
    if r > 1: [chip(CH[c][q % 4] + 24, B / 4 * .8, T(b + 2 * r + j, q / 4), .08, .125, (-.5, .5)[q % 2]) for j, c in enumerate(PROG[2 * r:2 * r + 2]) for q in range(16)]
for i, c in enumerate(PROG): dropmel(b + i, c, .40 + .04 * (i // 4))
arp(b, PROG, .15); fill(b, 15); fill(b, 31)
# ballad: he is suddenly very sincere. real piano and strings, half time
b = AT["ballad"]; put("drum", CRASH, T(b), .3); BAL = [("Bb", 34, (58, 62, 65, 70)), ("F", 33, (57, 60, 65, 69)), ("Gm", 31, (58, 62, 67, 70)), None, ("Gm", 31, (58, 62, 67, 70)), ("Eb", 27, (58, 63, 67, 70)), ("Eb", 27, (55, 58, 63, 67)), ("F", 29, (57, 60, 65, 69))]
def bandn(i, m, d, v, t, g): y, p = ORC[i].note(m, d, v); put("band", y, t - p / SR, g)
for i, x in enumerate(BAL):
    if x is None: continue
    bandn("piano", x[1] + 12, 3.6 * B, 74, T(b + i), .8); L = 2 if i == 2 else 4
    for q in range(L * 2): bandn("piano", x[2][(0, 2, 1, 3, 2, 3, 1, 2)[q]], .9 * B, 62 + 10 * (q == 0), T(b + i, q / 2) + R.uniform(0, .012), .75)
    for m in x[2][1:]: bandn("vln", m + 12 if m < 62 else m, L * B * .97, 62, T(b + i), .30)
    if i != 2: put("perc", CON["t"][0], T(b + i), .35); put("perc", CON["x"][0], T(b + i, 2), .5)
for q, d, m in ((0, 1.5, 74), (1.5, .5, 72), (2, 1.6, 70), (4, 1, 69), (5, 1, 72), (6, 2, 77), (16, 1.5, 74), (17.5, .5, 72), (18, 2, 70), (20, 1.5, 67), (21.5, .5, 70), (22, 1.8, 75), (24, 1.5, 74), (25.5, .5, 70), (26, 1.8, 70), (28, 1.5, 72), (29.5, .5, 74)): bandn("solo", m, d * B * .98, 84, T(b, q), .42)
for q, m in ((12, 70), (12.5, 65), (13, 62), (14.5, 58)): bandn("vlnP", m, .3, 90, T(b, q), .9)      # But not really
squirt(T(b, 22), .5, .35)      # slimy starfish
for k in ("band", "perc"): tapestop(k, T(b, 30), 1.9 * B)      # Oh wait...
for k in ("band",): bus[k][:, int(T(b, 32) * SR):int(T(b, 33) * SR)] = 0
# awkward: um. the dog is burning
b = AT["awkward"]; crickets(T(b, -.5), 7.5 * B, 1.0); sizzle(T(b, 2), T(AT["final"]) - T(b, 2), .7, 1.5); put("perc", COW[0], T(b, 3), .30); put("perc", GS, T(b, 5), .55, -.3)
b = AT["build"]; acid(b, 4, AC, 160, 4200, 11, .46, [(14, 16)]); riser(T(b), 15 * B, 1.0)
for q in range(14): kick(T(b, q), .48 + .03 * q)
for q in range(56):
    if q % (4 if q < 16 else 2 if q < 40 else 1) == 0: put("drum", CLAP, T(b, q / 4), .12 + .45 * (q / 56) ** 1.6)
for i, c in enumerate(("Gm", "Gm", "Eb", "F")): stab(CH[c], 3.4 * B if i < 3 else 1.6 * B, T(b + i), .30 + .06 * i, 1200 + 1100 * i)
cha(T(b, 14.5), 1.3); chas(T(b, 14.5)); arp(b + 2, ["Gm", "Eb"], .10); fill(b, 15)
b = AT["final"]; chorus(b, "okay"); arp(b, PROG, .12, octv=24); cha(T(b, 30.5), 1.0); squirt(T(b, 29), .5, .7); fill(b, 31)
b = AT["outro"]; impact(T(b), 1.2); groove(b, b + 4, 3, [(13, 16)]); bassline(b, PROG[:4], [(13, 16)]); supers(b, PROG[:4], .26); stabs(b, PROG[:4], g=.42, hole=[(13, 16)]); acid(b, 4, AC, 300, 3200, 10, .32, [(13, 16)])
hook(b, [(0, "C"), (8, "C"), (3.5, "h3"), (5, "C", 72), (7, "L"), (2, "C"), (10, "C"), (11.5, "h3"), (13, "C", 72), (15, "L")]); hooklead(T(b, 0)); hooklead(T(b, 8)); arp(b, PROG[:4], .20); fill(b, 15); sizzle(T(b, 13), 3.2, .9, .8); squirt(T(b, 16.6), .5, .6)
# ================================================ mix
duck = np.ones(N, np.float32); n = int(.34 * SR); dip = 1 - .80 * np.exp(-np.arange(n) / SR / .075) * np.clip(np.arange(n) / 60, 0, 1)
for t, g in kicks: i = int(t * SR); m = min(n, N - i); duck[i:i + m] = np.minimum(duck[i:i + m], 1 - (1 - dip[:m]) * g)
def rev(x, d, lo=350, hi=7000, pre=.012):      # hall made of fading noise
    m = int(d * 1.3 * SR); r = np.random.default_rng(3); t = np.arange(m) / SR; return np.stack([fftconvolve(x[c], flt(r.standard_normal(m), lo, hi) * np.exp(-t * 6.9 / d) * np.clip((t - pre) / .004, 0, 1))[:N] for c in (0, 1)]) * .02
def dly(x, beats, fb=.42, k=5):
    o = np.zeros_like(x); d = int(beats * B * SR)
    for i in range(1, k + 1): o[i % 2, d * i:] += x.mean(0)[:N - d * i] * fb ** i; o[1 - i % 2, d * i:] += x.mean(0)[:N - d * i] * fb ** i * .3
    return np.stack([flt(c, 500, 4500) for c in o])
WANT = {"kick": -14, "drum": -23, "perc": -23, "bass": -17, "acid": -21.5, "stab": -20, "lead": -17, "chip": -23, "band": -16, "fx": -24, "vox": -13, "gang": -21, "arp": -23.5}
def mix(guide=False):
    G = {"kick": .88, "drum": .60, "perc": .80, "bass": .74, "acid": .50, "stab": .66, "lead": .30 if guide else .52, "chip": 1.0, "band": .95, "fx": .55, "vox": 1.0, "gang": 1.0, "arp": 1.0}; D = {"bass": .85, "acid": .7, "stab": .95, "chip": .5, "lead": .25, "perc": .2, "band": 0, "fx": .4, "vox": 0, "gang": .2, "arp": .7}
    X = {k: v * G[k] * (1 - D.get(k, 0) * (1 - duck)) for k, v in bus.items()}
    for k, want in WANT.items():      # every bus to a set level, measured only where it plays
        q = np.sqrt((X[k][:, :N // 4410 * 4410].reshape(2, -1, 4410) ** 2).mean((0, 2))); q = q[q > q.max() * .06]
        if len(q): X[k] = X[k] * 10 ** ((want - ({"lead": 9, "vox": 1.5, "gang": 3, "band": 5}.get(k, 2.5) if guide else 0)) / 20) / np.sqrt((q ** 2).mean())
    X["lead"] = np.stack([flt(c, 160, 9500) for c in X["lead"]]); X["acid"] = np.stack([flt(c, 110) for c in X["acid"]]); X["stab"] = np.stack([flt(c, 170) for c in X["stab"]]); X["arp"] = np.stack([flt(c, 300, 9000) for c in X["arp"]])
    X["bass"] = np.tanh(X["bass"] * 1.5) / 1.5 * 1.15
    if guide:      # while he sings, the band makes room where the words are
        e = np.sqrt(np.maximum(flt(X["vox"].mean(0) ** 2, None, 5, 1), 1e-12)); e = np.clip(e / (np.percentile(e, 97) * .5), 0, 1).astype(np.float32)
        for k, a in (("stab", .60), ("acid", .5), ("chip", .5), ("lead", .5), ("band", .35), ("perc", .3), ("fx", .4), ("drum", .2), ("arp", .45)): m = np.stack([flt(c, 700, 5200, 1) for c in X[k]]); X[k] = X[k] - m * a * e
    if guide:      # nobody sings in the drop and the build: the band comes forward again
        g = np.ones(N, np.float32); g[int(T(AT["drop"]) * SR):int(T(AT["ballad"]) * SR)] = 1.38; g[int(T(AT["build"]) * SR):int(T(AT["final"]) * SR)] = 1.3
        for k in X: X[k] = X[k] * (g if k not in ("vox", "gang") else 1)
    send = X["stab"] * .30 + X["lead"] * .42 + X["drum"] * .16 + X["perc"] * .20 + X["band"] * .55 + X["chip"] * .3 + X["fx"] * .2 + X["vox"] * .16 + X["gang"] * .4 + X["arp"] * .25
    y = sum(X.values()) + rev(send, 1.5) * (1 - .5 * (1 - duck)) + dly(X["lead"] * .5 + X["chip"] * .35 + X["vox"] * .10 + X["arp"] * .18, .75) * duck
    lowm = flt(y.mean(0), None, 120); y = np.stack([flt(c, 120) for c in y]) + lowm; y = np.stack([flt(c, 26) for c in y]); y = np.tanh(y * 1.25) / 1.05
    pk = np.abs(y).max(0); from_ = np.maximum.reduceat(pk, np.arange(0, N, 64)); from scipy.ndimage import maximum_filter1d, uniform_filter1d; g = np.minimum(1, .84 / np.maximum(uniform_filter1d(maximum_filter1d(from_, 9), 9), 1e-6)); y = y * np.repeat(g, 64)[:N]
    e = np.ones(N); e[-SR:] = np.linspace(1, 0, SR); return np.clip(y * e, -.92, .92), X
y, X = mix(); sf.write(OUT + "/chili_beat.wav", y.T, SR, subtype="PCM_16"); print("beat %.1f s, %.0f s to make" % (N / SR, time.time() - t0), {k: round(float(20 * np.log10(np.sqrt((v ** 2).mean()) + 1e-9)), 1) for k, v in X.items()})
if VOX:
    from singer_mine import place; place(put, T, AT, B, SR, VOX); y, X = mix(True); sf.write(OUT + "/chili_song.wav", y.T, SR, subtype="PCM_16"); print("song done")
print({k: round(T(v), 2) for k, v in AT.items()})
if "STEMS" in os.environ: [sf.write(f"{OUT}/stem_{k}.wav", v.T, SR, subtype="PCM_16") for k, v in X.items()]

"""Title song "Piece of Shit": A, 150 BPM, 40 bars that loop. Cowpunk: a real kit, bass, piano and two guitars through a broken amp; he sings it dead serious.
Usage: python3 build_title_song.py WORK [--dry | --narrator]  (WORK/sing/<line>.wav = the chosen SoulX takes, see soulx_meta_title.py; --narrator only speaks WORK/nar/*.wav, the trailer voice: run it once first, needs Piper and tools/models)
Writes godot/hula/audio/title/piece_of_shit.ogg, godot/hula/data/data_title.json (sections, lyric times, mouth track) and WORK/stems/*.wav.
Form: intro 4 (trailer voice) | verse 8 | chorus 8 | break 4 (trailer voice) | verse 8 | chorus 8. title_card.gd reads the sections and lines from the json.
Instruments: FluidR3 GM (Frank Wen, MIT), played by fluidsynth; the amp, the room and every noise are made here."""
import hashlib, json, os, struct, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, sosfiltfilt, fftconvolve, resample_poly
SR = 44100; BPM = 150.0; BEAT = 60 / BPM; BAR = 4 * BEAT; NB = 60; N = int(round(NB * BAR * SR)); HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(HERE + "/../../godot/hula")
W = os.path.abspath(sys.argv[1]); rng = np.random.default_rng(69)
INTRO, V1, C1, BRK, V2, C2, BRIDGE, SOLO, C3 = 0, 4, 12, 20, 24, 32, 40, 48, 52
hz = lambda m: 440.0 * 2 ** ((m - 69) / 12); sm = lambda t: int(round(t * SR)); T = lambda n: np.arange(n) / SR
flt = lambda x, k, f, o=2: sosfilt(butter(o, f, k, fs=SR, output="sos"), x, axis=-1)
lp = lambda x, f, o=2: flt(x, "low", f, o); hp = lambda x, f, o=2: flt(x, "high", f, o); bp = lambda x, a, b, o=2: flt(x, "band", [a, b], o)
noise = lambda n: rng.standard_normal(n)
def narrator():
    from piper import SynthesisConfig; from piper.voice import PiperVoice
    m = HERE + "/../models/en_US-ryan-high.onnx"; v = PiperVoice.load(m, config_path=m + ".json", use_cuda=False); os.makedirs(W + "/nar", exist_ok=True)
    for n, t, l in (("n1", "Hula Vaquero!", 1.15), ("n2", "Rated X.", 1.15), ("n3", "For extremely fucking stupid.", 1.0), ("b1", "He came.", 1.2), ("b2", "He saw.", 1.2), ("b3", "He puked.", 1.25)):
        c = list(v.synthesize(t, syn_config=SynthesisConfig(length_scale=l, noise_scale=.7, noise_w_scale=.8))); y = np.concatenate([x.audio_float_array for x in c]).astype(float); i = np.where(np.abs(y) > .03)[0]; sf.write(f"{W}/nar/{n}.wav", y[max(0, i[0] - 200):i[-1] + 1200], c[0].sample_rate)
if "--narrator" in sys.argv: narrator(); sys.exit()
BUS = {}
def add(bus, t, x, g=1.0, pan=0.0):          # wraps round the loop
    b = BUS.setdefault(bus, np.zeros((2, N))); x = np.atleast_2d(x)
    if x.shape[0] == 1: a = (pan + 1) * np.pi / 4; x = np.vstack([x[0] * np.cos(a), x[0] * np.sin(a)]) * 1.25
    i = (sm(t) + np.arange(x.shape[1])) % N
    for c in (0, 1): np.add.at(b[c], i, x[c] * g)
def end(y, r=.02): m = min(len(y), sm(r)); y[-m:] *= np.linspace(1, 0, m); return y
def saw(f, n, ph=0.0):                       # polyBLEP saw; f may be an array
    f = np.broadcast_to(np.asarray(f, float), (n,)); dt = f / SR; p = (ph + np.cumsum(dt)) % 1; y = 2 * p - 1
    a = p < dt; q = p[a] / dt[a]; y[a] -= q + q - q * q - 1; a = p > 1 - dt; q = (p[a] - 1) / dt[a]; y[a] -= q * q + q + q + 1; return y
# ---- the players: every note is a recording of a real instrument (sampler.py)
class Part:
    def __init__(s, inst, seed=1, pan=0.0, wide=1.0, human=.005): s.ev = []; s.inst = inst; s.r = np.random.default_rng(seed); s.pan = pan; s.wide = wide; s.h = human
    def n(s, bar, q, m, d, v=100, j=None, late=0.0, bend=None): s.ev.append(((bar * 4 + q) * BEAT + late + s.r.normal(0, s.h if j is None else j), d * BEAT, m, float(np.clip(v + s.r.normal(0, 4), 1, 127)), bend))
    def render(s, orch, kit):
        o = {}
        def put(k, t, x, pre=0): b = o.setdefault(k, np.zeros((2, N))); ix = (sm(t) - pre + np.arange(x.shape[1])) % N; b[0][ix] += x[0]; b[1][ix] += x[1]      # wraps round the loop (a note is never longer than the loop, so no index comes twice)
        for t, d, m, v, bend in sorted(s.ev, key=lambda e: e[0]):
            if s.inst == "kit":
                for mic, x in kit.hit(m, v).items(): put(mic, t, x if d <= 0 else x[:, :sm(d)] * np.minimum(1, (sm(d) - np.arange(min(x.shape[1], sm(d)))) / 900.0))
            else:
                i = s.inst if isinstance(s.inst, str) else s.inst[0] if d > .52 * BEAT or len(s.inst) == 1 else s.inst[1]; x, pre = orch[i].note(m, d, v, bend(d) if bend else None); put("", t, x, pre)
        for k in o:
            if s.inst != "kit": x = o[k]; mid, sd = x.mean(0), (x[0] - x[1]) / 2 * s.wide; a = (s.pan + 1) * np.pi / 4; o[k] = np.vstack([(mid + sd) * np.cos(a), (mid - sd) * np.sin(a)]) * 1.414
        return o
def os4(f, x): return resample_poly(f(resample_poly(x, 4, 1, axis=-1)), 1, 4, axis=-1)[..., :x.shape[-1]]
def amp(x, drive=14.0, lo=110, hi=4600, mid=2.2, sag=.0):      # DI in, a cranked combo out
    x = x.mean(0) if x.ndim > 1 else x; x = x / (np.percentile(np.abs(x), 99.5) + 1e-9); x = hp(x, lo, 1); y = os4(lambda z: np.tanh(drive * z + .15) - .15, x); y = os4(lambda z: np.tanh(1.8 * z), hp(y, 60, 1)); y = lp(hp(y, 90), hi, 4); y = y + mid * .4 * bp(y, 700, 1800, 1) - .35 * bp(y, 300, 520, 1); return y / (np.percentile(np.abs(y), 99.5) + 1e-9)
def trem(x, f=5.5, d=.55): return x * (1 - d * (.5 + .5 * np.sin(2 * np.pi * f * T(x.shape[-1]))))
# ---- the violence
def punch(big=1.0):
    n = sm(.45); t = T(n); y = 1.3 * np.sin(2 * np.pi * np.cumsum(60 + 150 * np.exp(-t / .03)) / SR) * np.exp(-t / .10) + 1.5 * bp(noise(n), 700, 4200) * np.exp(-t / .018) + .8 * bp(noise(n), 200, 900) * np.exp(-t / .07); return end(np.tanh(2.4 * big * y))
def boom(d=1.5): n = sm(d); t = T(n); return end(np.tanh(3 * (lp(noise(n), 500) * 5 * np.exp(-t / .35) + np.sin(2 * np.pi * np.cumsum(38 + 80 * np.exp(-t / .08)) / SR) * np.exp(-t / .4) + bp(noise(n), 900, 6000) * np.exp(-t / .06))), .3)
def fart(d=.6, f0=92, f1=62, wet=1.0):       # pulses that will not keep time, through two cheeks
    n = sm(d); y = np.zeros(n); t = 0.0
    while t < d - .02:
        u = t / d; f = (f0 + (f1 - f0) * u) * (1 + .22 * np.sin(2 * np.pi * 5.5 * t + 1) * u + .10 * rng.standard_normal()); i = sm(t); m = min(n - i, sm(.011)); y[i:i + m] += np.exp(-T(m) / .0022) * (1 + .5 * rng.standard_normal()); t += 1 / max(30, f)
    y = bp(y, 130, 520, 1) * 2.4 + bp(y, 700, 1500, 1) * 1.1 + wet * .10 * bp(noise(n), 900, 3500) * np.abs(lp(y, 60)) * 8; tt = T(n); return end(np.tanh(3.2 * y) * np.minimum(1, tt / .01) * np.clip((d - tt) / .07, 0, 1) ** .7)
def splat(d=.5):
    n = sm(d); t = T(n); y = bp(noise(n), 250, 1800) * np.exp(-t / .05) * 1.6 + bp(noise(n), 1500, 6500) * np.exp(-t / .02)
    for k in range(9): i = sm(.03 + .4 * rng.random() ** 1.3); m = min(n - i, sm(.05)); tt = T(m); y[i:i + m] += .5 * np.sin(2 * np.pi * np.cumsum(300 + 900 * rng.random() + 4000 * tt) / SR) * np.exp(-tt / .012)
    return end(np.tanh(1.8 * y))
def whoosh(d=.3): n = sm(d); t = T(n); u = t / d; return end(np.sum([bp(noise(n), 300 * 2 ** k, 600 * 2 ** k) * np.exp(-((u * 4 - k) / 1.1) ** 2) for k in range(5)], 0) * np.sin(np.pi * u))
def glass(): n = sm(.7); t = T(n); y = hp(noise(n), 4000) * np.exp(-t / .02); [y.__setitem__(slice(i, None), y[i:] + .35 * np.sin(2 * np.pi * f * t[:n - i]) * np.exp(-t[:n - i] / .05)) for i, f in ((sm(.5 * rng.random() ** 1.5), 2500 + 6000 * rng.random()) for _ in range(22))]; return end(y)
def verb_ir(d, lo, hi, pre=.01): n = sm(d + pre); t = T(n); y = bp(noise((2, n)), lo, hi) * 10 ** (-3 * np.maximum(0, t - pre) / d) * (t > pre); return y / np.sqrt((y ** 2).sum(1, keepdims=True))
def cconv(x, ir): return np.fft.irfft(np.fft.rfft(x, axis=1) * np.fft.rfft(ir, N, axis=1), N, axis=1)      # round the loop

def ching(): n = sm(1.1); t = T(n); y = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, a, d in ((2637, 1, .35), (3951, .7, .28), (5274, .4, .2), (6644, .3, .12))); y += np.roll(y, sm(.09)) * (t > .09); return end(.35 * y + .9 * bp(noise(n), 900, 5000) * (np.exp(-t / .02) + (t > .16) * np.exp(-np.maximum(0, t - .16) / .05) * .7), .1)
def gun(d=.9): n = sm(d); t = T(n); return end(np.tanh(4 * (noise(n) * np.exp(-t / .012) + .7 * lp(noise(n), 1400) * 2 * np.exp(-t / .07) + .15 * bp(noise(n), 200, 2500) * np.exp(-t / .30))), .2)
def rack():      # a pump shotgun
    n = sm(.42); t = T(n); y = np.zeros(n)
    for a, f, g in ((0, 1500, .8), (.035, 2600, 1), (.19, 1100, .9), (.215, 2300, 1.2), (.235, 3400, .6)): u = np.maximum(0, t - a); y += (t >= a) * g * (bp(noise(n), f * .7, f * 1.5) * 2 * np.exp(-u / .012) + .5 * np.sin(2 * np.pi * f * u) * np.exp(-u / .015))
    return end(np.tanh(1.5 * y))
def horn(d=.8): n = sm(d); t = T(n); y = sum(saw(f * (1 - .01 * np.exp(-t / .05)), n) for f in (277, 349, 415)); return end(bp(np.tanh(2.5 * y), 300, 3000, 1) * np.minimum(1, t / .015) * np.clip((d - t) / .06, 0, 1))
def rev(d=1.4):      # a truck that should not have started
    n = sm(d); t = T(n); u = t / d; f = np.interp(u, [0, .15, .45, .55, .85, 1], [28, 38, 85, 60, 120, 95]); p = np.cumsum(f) / SR; k = np.exp(-((p * 4) % 1) * 5) * (.7 + .3 * np.sin(2 * np.pi * p)) * (1 + .35 * lp(noise(n), 40) * 8); return end(np.tanh(2.6 * (lp(k - k.mean(), 900) * 2.4 + .7 * bp(noise(n), 200, 2600) * k)) * np.minimum(1, t / .05), .12)
def knock(): n = sm(.3); t = T(n); return end(np.tanh(2 * (np.sin(2 * np.pi * 310 * t) * np.exp(-t / .03) + .7 * np.sin(2 * np.pi * 640 * t) * np.exp(-t / .018) + .9 * bp(noise(n), 700, 4500) * np.exp(-t / .006) + .5 * np.sin(2 * np.pi * 120 * t) * np.exp(-t / .06))))
def trickle(d=2.6):      # into a deep, quiet pool
    n = sm(d); y = np.zeros(n); t = 0.0
    while t < d - .1: i = sm(t); f0 = rng.uniform(500, 1500); m = min(n - i, sm(.06)); u = T(m); y[i:i + m] += rng.uniform(.2, 1) * np.sin(2 * np.pi * np.cumsum(f0 * (1 + 7 * u)) / SR) * np.exp(-u / .013); t += rng.exponential(.011)
    u = T(n) / d; return end((y + .5 * bp(noise(n), 1500, 6000)) * np.interp(u, [0, .06, .72, .75, .80, .84, .90, 1], [0, 1, 1, .1, .1, .7, .1, 0]), .1)
def barf(d=1.5, f0=118):      # a throat that has had enough, then the floor
    n = sm(d); t = T(n); u = t / d; f = f0 * np.interp(u, [0, .12, .5, 1], [.8, 1.25, 1.0, .7]) * (1 + .05 * lp(noise(n), 30) * 20); g = np.tanh(2.5 * saw(f, n)) * (1 + .8 * np.clip(lp(noise(n), 60) * 9, -1, 1)); o = np.interp(u, [0, .1, .5, 1], [.3, 1, .8, .5]); y = bp(g, 350, 800, 1) * 1.3 + bp(g, 900, 1500, 1) * o + .5 * bp(g, 2300, 3100, 1) * o; wet = bp(noise(n), 500, 4000) * np.clip(lp(noise(n), 22) * 14, 0, 1.6)
    return end(np.tanh(1.7 * (y * np.interp(u, [0, .04, .55, .8, 1], [0, 1, .9, .3, 0]) + 1.3 * wet * np.interp(u, [0, .12, .3, .8, 1], [0, .2, 1, .8, 0]))), .1)
def whimper():
    n = sm(1.0); t = T(n); y = np.zeros(n)
    for a, d, p, q in ((0, .30, 900, 640), (.40, .50, 1000, 560)): i = sm(a); m = sm(d); u = T(m) / d; f = p + (q - p) * u ** .7 + 14 * np.sin(2 * np.pi * 9 * u * d); ph = 2 * np.pi * np.cumsum(f) / SR; y[i:i + m] += (np.sin(ph) + .5 * np.sin(2 * ph) + .2 * np.sin(3 * ph) + .06 * bp(noise(m), 1500, 5000)) * np.sin(np.pi * u ** .7)
    return end(y * .6)
def bells(): n = sm(.25); t = T(n); return end(sum(rng.uniform(.4, 1) * np.sin(2 * np.pi * f * t + rng.random() * 6) * np.exp(-t / rng.uniform(.03, .09)) for f in rng.uniform(4200, 9800, 14)) * .22 + .3 * hp(noise(n), 7000) * np.exp(-t / .02))
def spit(): n = sm(.55); t = T(n); y = bp(noise(n), 1800, 7000) * np.exp(-t / .03) * np.minimum(1, t / .008); u = np.maximum(0, t - .26); return end(y + (t > .26) * (1.0 * np.sin(2 * np.pi * 1870 * u) * np.exp(-u / .09) + .6 * np.sin(2 * np.pi * 2915 * u) * np.exp(-u / .06) + .8 * bp(noise(n), 700, 3000) * np.exp(-u / .01)))
# ---- the tune
QU = {"": (0, 4, 7), "7": (0, 4, 7, 10), "m": (0, 3, 7), "dim": (0, 3, 6, 9)}; PCS = dict(zip("C C# D D# E F F# G G# A Bb B".split(), range(12)))
def ch(c): r = c[:2] if c[1:2] in ("#", "b") else c[:1]; return PCS[r], QU[c[len(r):]]
def tr(c, k): r = c[:2] if c[1:2] in ("#", "b") else c[:1]; return [n for n, x in PCS.items() if x == (PCS[r] + k) % 12][0] + c[len(r):]
B1 = lambda t: [[(x.split(":")[0], float(x.split(":")[1]) if ":" in x else 4 / len(b.split())) for x in b.split()] for b in t.split("|")]
VF = B1("A | A7 D | F#m | B7 E7 | D | Dm A | F#7 | B7 E7"); CF = B1("A | C#7 F#m | D | D#dim E7 | A | A7 D | A F#7 | B7:1 E7:1 A:2"); UP = [[(tr(c, 2), d) for c, d in b] for b in CF]; UP[7] = [("C#7", 1), ("F#7", 1), ("B", 1), ("E7", 1)]
FORM = B1("A | A | F G | E7") + VF + CF + B1("A | Bb A | Gm A | Bb E7") + VF + CF + B1("F#m D | A E | D A | Bm C#7 | F#m D | A E | Bm G | C#7 E7") + B1("A C | D F | A C | D F#7") + UP; assert len(FORM) == NB
bt = lambda b, q=0.0: b * BAR + q * BEAT
def at(b, q=0.0):      # the chord under a moment
    b = b + int(q // 4); q = q % 4; b %= NB; u = 0
    for c, d in FORM[b]:
        if q < u + d - 1e-6: return c
        u += d
    return FORM[b][-1][0]
SEC = (("intro", INTRO), ("verse", V1), ("chorus", C1), ("break", BRK), ("verse2", V2), ("chorus2", C2), ("bridge", BRIDGE), ("solo", SOLO), ("chorus3", C3)); sect = lambda b: [n for n, a in SEC if b >= a][-1]
STOP = (11, 31)      # the last bar of each verse: everybody hits "truck" / "bone" and gets out of the way of the joke
low = lambda pc, lo=28: lo + (pc - lo) % 12
def near(m, c, dirn=-1):      # the harmony note a third (or a fourth) under or over m that belongs to the chord
    r, q = ch(c); pcs = {(r + x) % 12 for x in q}; sc = pcs | {(r + x) % 12 for x in ((2, 5, 9) if q[1] == 4 else (2, 5, 8))}
    for S in (pcs, sc):
        for k in (3, 4, 5): 
            if (m + dirn * k) % 12 in S: return m + dirn * k
    return m + dirn * 4
UPB = lambda d: lambda t: float(np.interp(t, [0, .02, .13], [-2, -1.9, 0])); FALL = lambda d: lambda t: float(np.interp(t, [d * .55, d + .05], [0, -7])); VIB = lambda d: lambda t: .22 * np.sin(2 * np.pi * 5.6 * t) * float(np.interp(t, [.18, .40], [0, 1])); UPV = lambda d: lambda t: UPB(d)(t) + VIB(d)(t); GLI = lambda d: lambda t: float(np.interp(t, [0, d * .5], [-5, 0]))
from sampler import nn, orchestra, drums
def tune(ps, bar, txt, v=100, tup=0, gate=.95, harm=None, hv=-8):      # "A4/1 _/.5 E5^/.5": ^ bent up into, ~ vibrato, ! accent, > falls off, / beats. ps = one Part or several; harm = Parts that take the third underneath
    q = 0.0
    for w in txt.replace("|", " ").split():
        a, d = w.split("/"); d = float(d)
        if a != "_":
            f = "".join(x for x in a if x in "^~!>%"); m = nn(a.strip("^~!>%")) + tup; b = UPV if "^" in f and "~" in f else UPB if "^" in f else VIB if "~" in f else FALL if ">" in f else GLI if "%" in f else None; vv = v + (14 if "!" in f else 0)
            for p in (ps if isinstance(ps, (list, tuple)) else [ps]): p.n(bar, q, m, d * gate, vv, bend=b)
            for p in harm or []: p.n(bar, q, near(m, at(bar, q)), d * gate, vv + hv, bend=b)
        q += d

def band():
    P = {}; mk = lambda k, inst, **kw: P.setdefault(k, Part(inst, seed=len(P) + 3, **kw)); D = {k: mk("d_" + k, "kit", human=.0025) for k in ("kick", "snare", "hats", "cym", "toms")}
    bass, gl, gr, ml, mr, cl, tw, ny = mk("bass", "bass"), mk("gl", "gG"), mk("gr", "gB"), mk("ml", "cG"), mk("mr", "cB"), mk("clean", "cB", human=.004), mk("twang", "gG"), mk("nylon", "nylon", pan=-.45)
    pn, t1, t2, t3, tb, tu, hn = mk("piano", "piano", pan=.35, wide=.8), mk("tpt1", ("tpt", "tptS"), pan=-.30, wide=.7), mk("tpt2", ("tpt", "tptS"), pan=.30, wide=.7), mk("tptM", "tptM", pan=.15), mk("tbn", ("tbn", "tbnS"), pan=.12, wide=.7), mk("tuba", "tuba", wide=.6), mk("horn", "horn", pan=.4)
    v1, va, vc, sp, pz, tm, fd, cp = mk("vln", ("vln", "vlnS"), pan=-.45), mk("vla", "vla", pan=.25), mk("vc", ("vc", "vcS"), pan=.40), mk("spic", "vlnS", pan=-.35), mk("pizz", "vlnP", pan=-.40), mk("trem", "vlnT", pan=-.2), mk("fiddle", ("solo", "soloS"), pan=-.18, wide=.6, human=.008), mk("cpizz", "vcP", pan=.35); gk, xy = mk("glock", "glock", pan=.5), mk("xylo", "xylo", pan=-.55)
    d = lambda k, b, q, m, v, L=0: D[k].n(b, q, m, L, v); clap = []; tamb = []; timp = []
    # ---- drums
    for b in range(NB):
        s = sect(b); r = b - dict(SEC)[s]; fill = lambda ns: [d("toms" if m[0] == "t" else "snare", b, q, m, v) for q, m, v in ns]; E8 = np.arange(0, 4, .5)
        if s == "intro":
            if r < 2: [d("toms", b, q, "t3" if q % 2 < 1 else "t2", 118 if q % 1 == 0 else 70 + 8 * r) for q in E8]; [d("kick", b, q, "kick", 120) for q in ((0, 2) if r == 0 else (0, 1.5, 2, 3))]; [d("snare", b, q, "snare", 34 + 12 * q) for q in np.arange(2, 4, .25)] if r == 1 else None
            else: [d("kick", b, q, "kick", 122) for q in (0, 1.5, 2)]; [d("snare", b, q, "rim", 118) for q in ((1, 3) if r == 2 else (1,))]; [d("hats", b, q, "open" if q % 1 == 0 else "half", 96) for q in E8 if r == 2 or q < 2]
            if r in (0, 2): d("cym", b, 0, "crash" if r == 0 else "crash2", 120)
            if r == 3: fill([(1.5, "snare", 90), (1.75, "snare", 98), (2, "t1", 112), (2.25, "t2", 114), (2.5, "t3", 124)]); d("cym", b, 2.5, "china", 118); d("kick", b, 2.5, "kick", 126); d("hats", b, 3.5, "open", 80, .3)
        elif s in ("verse", "verse2"):
            if b in STOP: [(d("kick", b, q, "kick", 126), d("snare", b, q, "rim", 122)) for q in (0, 2)]; d("cym", b, 0, "crash", 104); d("cym", b, 2, "crash2", 112); fill([(3, "t1", 100), (3.25, "t1", 104), (3.5, "t2", 112), (3.75, "t3", 118)])
            else:
                [d("kick", b, q, "kick", v) for q, v in (((0, 118), (2, 114), (2.5, 84)) if s == "verse" else ((0, 118), (1.5, 88), (2, 114), (2.5, 92)))]
                for q in np.arange(0, 4, .25): acc = q % 2 == 1; d("snare", b, q, "rim" if acc and s == "verse2" else "snare", 112 if acc else 58 if q % .5 == 0 else 34) if acc or q % .5 == 0 or (r % 2 == 1 and q in (1.75, 3.75, 2.25)) else None      # the train, with ghosts
                if s == "verse": [d("hats", b, q, "hh", 92 if q % 1 == .5 else 66) for q in E8]; d("hats", b, 3.5, "half", 74, .25) if r % 4 == 3 else None
                else: [d("cym", b, q, "bell" if q % 1 == .5 else "ride", 80 if q % 1 == .5 else 92) for q in E8]; [d("hats", b, q, "chik", 86) for q in (1, 3)]
                if r == 0: d("cym", b, 0, "crash", 108)
                if r in (3, 7): fill([(3, "snare", 74), (3.25, "snare", 86), (3.5, "t1", 98), (3.75, "t2", 104)])
                if r == 5: fill([(3.5, "snare", 80), (3.75, "snare", 92)])
        elif s.startswith("chorus"):
            hot = s != "chorus"; [d("kick", b, q, "kick", v) for q, v in (((0, 124), (.5, 104), (2, 122), (2.5, 108)) if r % 2 == 0 else ((0, 124), (1.5, 104), (2.5, 116), (3.5, 96)))]; [d("snare", b, q, "rim", 124) for q in (1, 3)]; [d("snare", b, q, "snare", 40) for q in (1.75, 2.25)]; clap += [(b, 1), (b, 3)]
            [d("hats" if not hot or r % 2 else "cym", b, q, "open" if not hot or r % 2 else "ride", 100 if q % 1 == 0 else 78) for q in (range(4) if s == "chorus" else E8)]; tamb += [(b, q, 96 if q % 1 else 74) for q in E8] if hot else [(b, q, 88) for q in (.5, 1.5, 2.5, 3.5)]
            if r % 2 == 0: d("cym", b, 0, "crash" if r % 4 == 0 else "crash2", 116)
            if r == 3: fill([(3, "snare", 104), (3.25, "snare", 108), (3.5, "t1", 116), (3.75, "t3", 118)])
            if r == 5: fill([(3.5, "t1", 104), (3.75, "t2", 108)])
            if r == 7: [(d("kick", b, q, "kick", 124), d("cym", b, q, "crash" if q else "china", 110)) for q in (0, 1, 2)]; fill([(3, "snare", 100), (3.25, "snare", 106), (3.5, "t2", 114), (3.75, "t3", 120)] if s != "chorus3" else [(2.5, "t1", 104), (2.75, "t1", 108), (3, "t2", 112), (3.25, "t2", 114), (3.5, "t3", 118), (3.75, "t3", 122)])
        elif s == "break":
            d("kick", b, 0, "kick", 124); d("kick", b, 2, "kick", 112); d("cym", b, 0, "crash2" if r % 2 == 0 else "china", 104); [d("snare", b, q, "snare", v) for q, v in ((0, 104), (.75, 60), (1, 88), (1.5, 62), (1.75, 74), (2, 104), (2.75, 60), (3, 88), (3.25, 70), (3.5, 82), (3.75, 90))]; tamb += [(b, q, 84) for q in (1, 1.5, 3, 3.5)]      # a bullfight
            if r == 3: fill([(2 + i * .25, "snare" if i < 4 else "t1" if i < 6 else "t3", 76 + 6 * i) for i in range(8)])
        elif s == "bridge":
            if r < 4: [d("snare", b, q, "stick", 96) for q in (1, 3)]; [d("kick", b, q, "kick", 92) for q in (0, 2.5)]; [d("cym", b, q, "ride", 62 if q % 1 == 0 else 44) for q in E8]; [d("hats", b, q, "chik", 70) for q in (1, 3)]
            else: d("kick", b, 0, "kick", 118); d("kick", b, 2.5, "kick", 104); d("snare", b, 2, "rim", 116 + 2 * (r - 4)); [d("toms", b, q, "t3" if q % 2 == 0 else "t2", 70 + 8 * (r - 4) + (14 if q % 1 == 0 else 0)) for q in E8 if q != 2]; d("cym", b, 0, "crash2", 100) if r % 2 == 0 else None
            if r == 7: fill([(q, "snare", 46 + 20 * q) for q in np.arange(0, 4, .25)])
        else:
            [d("kick", b, q, "kick", 122) for q in range(4)]; [d("snare", b, q, "rim" if q % 2 == 1 else "snare", 122 if q % 2 == 1 else 66 if q % 1 else 46) for q in E8]; [d("hats", b, q, "half", 98 if q % 1 == 0 else 72) for q in E8]; d("cym", b, 0, "crash" if r % 2 == 0 else "china", 118); tamb += [(b, q, 90) for q in (.5, 1.5, 2.5, 3.5)]
            if r in (1, 3): fill([(3, "t1", 112), (3.25, "t1", 108), (3.5, "t2", 116), (3.75, "t3", 122)])
    # ---- bass: roots, fifths, and always walking towards the next chord
    for b in range(NB):
        s = sect(b); r = b - dict(SEC)[s]; q0 = 0.0
        for i, (c, L) in enumerate(FORM[b]):
            R, Q = ch(c); m = low(R); nx = low(ch(at(b, q0 + L))[0]); step = nx - m; five = m + Q[2] if m + Q[2] < 43 else m + Q[2] - 12; ap = nx - 1 if (nx - 1) != m else nx + 1; third = m + Q[1]
            if s == "intro" and r < 2: 
                [bass.n(b, q, 33 + x, .44, 112) for q, x in zip(np.arange(0, 4, .5), (0, 0, 3, 0, 5, 0, 6, 5))]
            elif b in STOP: bass.n(b, q0, m, 1.0 if i else .8, 122)
            elif s in ("verse", "verse2"):
                w = {4.0: [(0, m), (1, five), (2, m), (2.5, third), (3, five), (3.5, ap)], 2.0: [(0, m), (1, third if s == "verse2" else five), (1.5, ap)]}[float(L)]; [bass.n(b, q0 + q, x, (w[k + 1][0] if k + 1 < len(w) else L) - q - .06, 112 if q % 1 == 0 else 94) for k, (q, x) in enumerate(w)]
            elif s == "bridge" and r < 4: bass.n(b, q0, m, L * .62, 98); bass.n(b, q0 + 1.5, five if L == 2 else m, .42, 80)
            elif s == "break": [bass.n(b, q0 + q, x, .4, 110) for q, x in (((0, m), (.75, m), (1, five), (1.5, ap)) if L == 2 else ((0, m), (.75, m), (1, five), (1.5, m), (2, m), (2.75, m), (3, five), (3.5, ap)))]
            else:
                for q in np.arange(0, L, .5): x = ap if q == L - .5 else m + 12 if q % 2 == 1.5 and m < 36 else five if q % 2 == 1 and s in ("solo", "chorus3") else m; bass.n(b, q0 + q, x, .45, 116 if q % 1 == 0 else 100)
            if s in ("verse2", "solo") and b not in STOP: [tu.n(b, q0 + q, x + (12 if x < 34 else 0), .5, 104) for q, x in ((0, m), (1, five))] + ([tu.n(b, q0 + 2, m + (12 if m < 34 else 0), .5, 104), tu.n(b, q0 + 3, five + (12 if five < 34 else 0), .5, 100)] if L == 4 else [])      # oom-pah, because he deserves one
            q0 += L
    # ---- rhythm guitars, nylon, piano
    def power(p, b, q, c, dur, v, up=False, lo=40): R = low(ch(c)[0], lo); five = 7 if ch(c)[1][2] == 7 else 6; ns = (R, R + five, R + 12); [p.n(b, q, m, dur, v - 3 * i, .003, .007 * (2 - i if up else i)) for i, m in enumerate(ns)]
    def tri(c, lo, n=3): R, Q = ch(c); pcs = [(R + x) % 12 for x in Q]; return [m for m in range(lo, lo + 24) if m % 12 in pcs][:n]
    for b in range(NB):
        s = sect(b); r = b - dict(SEC)[s]; C = lambda q: at(b, q); E8 = np.arange(0, 4, .5)
        if s == "intro":
            for q, x in zip(E8, (0, 0, 3, 0, 5, 0, 6, 5)):
                if r < 2: [p.n(b, q, 45 + x, .4, 118 if q % 1 == 0 else 100) for p in (ml, mr)]; tb.n(b, q, 45 + x, .4, 90 + 10 * r)
            if r == 1: [power(p, b, 3.5, "D", .5, 118) for p in (gl, gr)]
            if r == 2: [power(p, b, q, C(q), L, 120) for p in (gl, gr) for q, L in ((0, .7), (.75, .25), (1, .9), (2, .7), (2.75, .25), (3, .9))]
            if r == 3: [power(p, b, q, "E7", L, 124) for p in (gl, gr) for q, L in ((0, 1.4), (1.5, .4), (2.5, 1.3))]
        elif b in STOP: [power(p, b, q, C(q), .8, 124) for p in (gl, gr) for q in (0, 2)]; [pn.n(b, q, m, .7, 116) for q in (0, 2) for m in tri(C(q), 57, 4)]; [tb.n(b, q, 47 + (5 if q else 0), .8, 116) for q in (0, 2)]
        elif s in ("verse", "verse2"):
            for q in E8:
                c = C(q); R = low(ch(c)[0], 45); t = tri(c, 55)
                if q % 1 == 0: ny.n(b, q, (R if q % 2 == 0 else R - 5 if R - 5 >= 43 else R + 7), .9, 100)
                else: [ny.n(b, q, m, .28, 86, late=.006 * i) for i, m in enumerate(tri(c, 60))]
                if q % 1 == .5: [cl.n(b, q, m, .16, 104, late=.004 * i) for i, m in enumerate(tri(c, 62))]; [pn.n(b, q, m, .22, 74 if s == "verse" else 92) for m in t]
                elif s == "verse2": pn.n(b, q, low(ch(c)[0], 33), .4, 84); pn.n(b, q, low(ch(c)[0], 45), .4, 78)
            if s == "verse2": [(ml.n(b, q, low(ch(C(q))[0], 40), .3, 108 if q % 1 == 0 else 84), mr.n(b, q, low(ch(C(q))[0], 40), .3, 108 if q % 1 == 0 else 84)) for q in E8]; [sp.n(b, q, m, .2, 84) for q in (.5, 1.5, 2.5, 3.5) for m in tri(C(q), 67, 2)]
            elif r % 2 == 0: [cp.n(b, q, low(ch(C(q))[0], 45) + x, .6, 88) for q, x in ((0, 0), (1, 7), (2, 12), (3, 7))]
        elif s.startswith("chorus"):
            pat = ((0, 1.4), (1.5, .45), (2, .9), (3, .45), (3.5, .45)) if r not in (0, 4, 7) else ((0, .9), (1, .45), (1.5, .45), (2, .9), (3, .45), (3.5, .45)) if r != 7 else ((0, .9), (1, .9), (2, .7), (2.75, .2), (3, .9)); [power(p, b, q, C(q), x, 122 if q % 1 == 0 else 108, q % 1 != 0) for q, x in pat for p in (gl, gr)]
            for q in E8: [pn.n(b, q, m, .34, (112 if q % 1 == 0 else 92)) for m in tri(C(q), 64 if s != "chorus" else 60, 4 if s != "chorus" else 3)]; pn.n(b, q, low(ch(C(q))[0], 33) + (12 if q % 1 else 0), .4, 104)
            if r == 7: [pn.n(b, 2.0 + i * .125, m, .14, 100) for i, m in enumerate(range(93, 69, -2))] if s != "chorus3" else None
        elif s == "break":
            for q, st in ((0, 1), (.5, 0), (.75, 0), (1, 1), (1.5, 0), (2, 1), (2.5, 0), (2.75, 0), (3, 1), (3.5, 0)): t = tri(C(q), 48, 6); t = t if st else t[::-1][:4]; [ny.n(b, q, m, .45, 116 if st else 92, late=.011 * i) for i, m in enumerate(t)]
            [power(p, b, q, C(q), x, 118) for p in (gl, gr) for q, x in ((0, .5), (2, .5), (3.5, .4))]; [pn.n(b, q, m, .3, 100) for q in (0, 2) for m in tri(C(q), 45, 4)]
        elif s == "bridge":
            for h in (0, 2):
                c = C(h); R, Q = ch(c); lo = low(R, 45); ar = [lo, lo + 7 if len(Q) < 4 else lo + Q[2], lo + 12 + Q[1], lo + 12 + Q[2]]; order = (0, 1, 2, 3); [ny.n(b, h + i * .5, ar[k], 1.6 if k == 0 else .9, 104 if i == 0 else 88) for i, k in enumerate(order)]
                if r >= 4: [ny.n(b, h + .25 + i * .5, ar[k] + (12 if k < 2 else 0), .4, 74) for i, k in enumerate((3, 2, 1, 2))]; [power(p, b, h, c, 1.9, 104 + 3 * (r - 4)) for p in (gl, gr)]
                pn.n(b, h, low(R, 33), 1.9, 92); [pn.n(b, h, m, 1.9, 70 + 4 * r) for m in tri(c, 60)]
        else:
            for q in E8:
                c = C(q); [p.n(b, q, low(ch(c)[0], 40), .3, 116 if q % 1 == 0 else 92) for p in (ml, mr)]
                if q % 1 == .5: [cl.n(b, q, m, .16, 108, late=.004 * i) for i, m in enumerate(tri(c, 62))]; [pn.n(b, q, m, .22, 104) for m in tri(c, 64)]
                else: pn.n(b, q, low(ch(c)[0], 33), .4, 104)
    # ---- the tunes: intro
    tune(t1, 0, "_/4 | _/3 E5/.25 E5/.25 A5/.5", 100, harm=[t2]); tune(t1, 2, "A5!/.5 _/.25 A5/.25 C6/.5 A5/.5 B5!/.5 _/.25 B5/.25 D6/.5 B5/.5 | E5/.25 G#5/.25 B5/.25 D6/.25 B5!/.5 _/1 E5!/.9", 104, harm=[t2]); [tm.n(b, 0, m, 3.9, 60 + 25 * b) for b in (0, 1) for m in (57, 64, 69 if b else 63)]; tune(v1, 2, "A5/2 B5/2 | G#5/2 _/.5 E6!/1", 104); tune(vc, 2, "F3/2 G3/2 | E3/2 _/.5 E3!/1", 110); tune(tw, 0, "A3^/1.5 C4/.5 D4~/2 | Eb4^/1 D4/1 C4/.5 A3~/1.5", 104); timp += [(0, 0, 45, 120), (1, 0, 45, 118), (2, 0, 41, 110), (2, 2, 43, 112), (3, 0, 40, 118), (3, 2.5, 40, 124)]
    # verse 1: a fiddle and a guitar arguing in the gaps
    tune(fd, V1 + 1, "_/2 F#5^/.25 A5/.25 D6/.5 C#6/.25 A5/.25 F#5/.5", 104); tune(tw, V1 + 3, "_/2 E4^/.5 G#4/.25 B4/.25 D5^/.5 B4/.5", 106); tune(fd, V1 + 5, "_/2 E6/.25 C#6/.25 A5/.25 C#6/.25 E6/.5 F#6~/.5", 104); tune(pz, V1 + 4, "_/1 A5/.5 F#5/.5 _/1 D5/.5 F#5/.5 | A5/.5 F5/.5 D5/.5 F5/.5 _/2 | A#5/.5 _/.5 C#6/.5 _/.5 E6/.5 C#6/.5 A#5/.5 F#5/.5", 96); tune(tw, V1, "A3/.5 _/.5 C#4/.5 E4/.5 _/.5 F#4/.5 E4/.5 C#4/.5", 84); tune(tw, V1 + 2, "F#3/.5 _/.5 A3/.5 C#4/.5 _/.5 E4/.5 C#4/.5 A3/.5", 84); tune(va, V1 + 4, "F#4/4 | F4/2 E4/2 | E4/4", 70); tune(vc, V1 + 4, "D3/4 | D3/2 C#3/2 | A#2/4", 76)
    # verse 2: muted trumpets making fun of him, a trombone sliding about, xylophone for his brain
    tune(t3, V2 + 1, "_/2 A5/.5 F#5/.25 A5/.25 D6^~/1", 104, harm=[t3]); tune(tb, V2 + 3, "_/2 E4%/.9 _/.1 B3%/.9", 112); tune(t3, V2 + 5, "_/2 C#6/.25 A5/.25 E5/.25 A5/.25 C#6^>/1", 104, harm=[t3]); tune(xy, V2 + 2, "F#6/.5 C#6/.5 A5/.5 C#6/.5 F#6/.25 E6/.25 D6/.25 C#6/.25 B5/.5 A5/.5 | D#6/.5 B5/.5 F#6/.5 D#6/.5 _/2", 100); tune(tb, V2 + 6, "F#3/1.5 A#3/.5 C#4/1 E4/1", 104); tune(xy, V2 + 6, "_/.5 C#6/.25 A#5/.25 F#5/.5 _/.75 E6/.25 C#6/.5 A#5/.5 F#5/.5", 96)
    tune(v1, V2 + 4, "A5/1.5 F#5/.5 D5/1 F#5/1 | F5/1.5 A5/.5 C#6/2 | A#5/2 C#6/1 E6/1", 86); tune(fd, V2 + 2, "_/3 F#5/.25 A5/.25 C#6/.5", 96)
    # choruses: trumpets in thirds answer him, strings go down where he goes up
    for c, k in ((C1, 0), (C2, 0), (C3, 2)):
        hot = c != C1; L2 = [t2]; tune(t1, c, "_/1 E5/.25 E5/.25 A5!/.5 _/1 C#6/.25 C#6/.25 E6!/.5 | _/2 F#5/.25 A5/.25 C#6/.5 B5/.25 A5/.25 G#5/.5 | F#5/1.5 A5/.5 D6/1 C#6/.5 B5/.5 | A5/1 C6/1 B5/.25 A5/.25 G#5/.25 F#5/.25 E5/.5 G#5/.5 | _/1 A5/.25 A5/.25 C#6!/.5 _/1 E5/.25 A5/.25 C#6!/.5 | _/2 A5/.25 B5/.25 C#6/.25 D6/.25 A5/.5 F#5/.5 | E5/1 A5/1 F#5/.5 A#5/.5 C#6/1 | B5!/1 D6!/1 C#6!/.5 _/.25 C#6/.25 A5/.5 E5/.5", 104, k, harm=L2)
        tune(v1, c, "C#6/4 | B5/2 A5/2 | A5/2 F#5/2 | A5/2 G#5/2 | A5/4 | G5/2 F#5/2 | E5/2 E5/2 | D#5/1 D5/1 C#5/2", 84 if c == C1 else 104, k + (12 if hot else 0)); tune(va, c, "E4/4 | F4/2 F#4/2 | F#4/2 D4/2 | F#4/2 E4/2 | C#4/4 | C#4/2 D4/2 | C#4/2 C#4/2 | B3/1 B3/1 A3/2", 90, k); tune(vc, c, "A2/4 | C#3/2 F#2/2 | D3/2 F#3/1 A3/1 | D#3/2 E3/2 | A2/4 | G3/2 F#3/2 | E3/2 F#3/2 | B2/1 E3/1 A2/2", 100, k)
        tune(tb, c, "A3!/.75 _/.25 E3/.5 A3/.5 C#4/.5 A3/.5 E3/.5 A3/.5 | C#4!/1 G#3/1 F#3!/1 A3/1 | D3!/1.5 F#3/.5 A3/1 F#3/1 | D#3/1 A3/1 E3!/1 G#3/1 | A3!/.75 _/.25 E3/.5 A3/.5 C#4/.5 A3/.5 E3/.5 A3/.5 | G3!/1 A3/1 F#3!/1 D3/1 | E3/1 A3/1 A#3/1 C#4/1 | D#4!/.9 _/.1 D4!/.9 _/.1 C#4!/.5 _/.25 C#4/.25 A3/1", 100, k)
        tune(tw, c, "_/4 | _/4 | D4/.25 F#4/.25 A4/.25 D5/.25 F#5^/1 E5/.5 D5/.5 A4/1 | C5/.5 A4/.5 F#4/.5 A4/.5 G#4/.25 B4/.25 D5/.25 E5/.25 G#5~/1 | _/4 | _/2 F#5^/.5 E5/.25 D5/.25 A4/1 | _/4 | _/2 A4/.25 C5/.25 C#5/.25 E5/.25 A5^/1", 104, k)
        if hot:
            for b in range(7):
                for h in (0, 2): t = tri(at(c + b, h), 69 + k, 4); [sp.n(c + b, h + i * .25, t[x], .2, 92 if i % 2 == 0 else 74) for i, x in enumerate((0, 1, 2, 3, 2, 1, 2, 1))]      # sixteenths over the top
            tune(gk, c, "E6/1 A6/1 C#7/1 E7/1 | _/2 C#7/.5 A6/.5 F#6/1 | F#6/.5 F#6/.5 F#6/1 F#6/.5 F#6/.5 F#6/1 | F#6/.5 A6/.5 D6/.75 E6/.25 F#6/2" if c == C2 else "E6/1 A6/1 C#7/1 E7/1 | _/2 C#7/.5 A6/.5 F#6/1 | A6/1 F#6/1 D6/1 F#6/1 | F#6/1 A6/1 B6/.5 G#6/.5 E6/1", 88, k)      # the second one is standing in a Christmas tree
        if c == C3: tune(hn, c, "E4/4 | F4/2 A4/2 | A4/2 F#4/2 | A4/2 B4/2 | C#5/4 | C#5/2 A4/2 | A4/2 A#4/2 | B4/1 B4/1 C#5/2", 96, k); [timp.append((c + b, 0, low(ch(at(c + b))[0], 40), 116)) for b in range(8)]
        else: timp += [(c, 0, 45, 114), (c + 4, 0, 45, 112), (c + 7, 0, 47, 112), (c + 7, 1, 40, 114), (c + 7, 2, 45, 118)]
    # the bullfight
    tune(t1, BRK, "A5!/.75 _/1.75 A5/.25 Bb5/.25 C#6/.5 Bb5/.5 | A5!/.75 _/1.75 G5/.25 A5/.25 Bb5/.5 A5/.5 | D6!/.75 C#6/.25 Bb5/.5 A5/.5 C#6~/1.9 _/.1 | _/2 E5/.25 F5/.25 G#5/.25 A5/.25 B5!/.5 D6!/.5", 110, harm=[t2]); tune(v1, BRK, "_/2 E5/.25 F5/.25 G5/.25 A5/.25 Bb5/.5 A5/.5 | _/2 E5/.25 F5/.25 G5/.25 A5/.25 C#6/.5 A5/.5 | Bb5/2 A5/2 | _/1.5 B4/.25 D5/.25 E5/.25 F5/.25 G#5/.25 A5/.25 B5/.25 C#6/.25 D6/.25 E6/.25", 110); tune(vc, BRK, "A2/4 | Bb2/2 A2/2 | G2/2 A2/2 | Bb2/2 E3/2", 108); timp += [(BRK + b, q, m, 114) for b, q, m in ((0, 0, 45), (1, 0, 46), (1, 2, 45), (2, 0, 43), (2, 2, 45), (3, 0, 46), (3, 2, 40), (3, 3, 40))]
    # the bridge: a solo violin takes it as seriously as he does
    tune(fd, BRIDGE, "C#6~/2 A5~/1.5 F#5/.5 | E5~/2 G#5/1 B5^/1 | A5~/2 E6^~/2 | D6~/1.5 C#6/.5 B5/1 F5^/1 | F#5~/1 A5/.5 C#6/.5 F#6^~/2 | E6~/2 B5/.5 C#6/.5 G#5/1 | F#5/.5 B5/.5 D6~/1 B5/.5 G5/.5 D6~/1 | C#6/.5 F6/.5 G#6~/1 E6/.25 D6/.25 B5/.25 G#5/.25 E5/.5 E6!/.5", 98)
    for b, (a, m, z) in enumerate((("A4/2 A4/2", "C#4/2 D4/2", "F#2/2 D3/2"), ("A4/2 G#4/2", "E4/2 B3/2", "C#3/2 B2/2"), ("F#4/2 E4/2", "D4/2 C#4/2", "A2/2 A2/2"), ("F#4/2 F4/2", "D4/2 C#4/2", "B2/2 C#3/2"), ("A5/2 A5/2", "C#5/2 D5/2", "F#2/2 D3/1 E3/1"), ("A5/2 G#5/2", "E5/2 B4/2", "C#3/2 B2/2"), ("B5/2 B5/2", "F#5/2 D5/2", "B2/2 G2/1 A2/1"), ("C#6/2 D6/2", "F5/2 E5/2", "C#3/2 E3/2"))): v = 66 + 6 * b; tune(v1, BRIDGE + b, a, v); tune(va, BRIDGE + b, m, v + 6); tune(vc, BRIDGE + b, z, v + 12); tune(hn, BRIDGE + b, m, v, -12 if b > 3 else 0) if b > 3 else None
    tune(t1, BRIDGE + 6, "_/2 G5/1 B5/1 | C#6/2 B5!/.5 _/.5 E5/.25 G#5/.25 B5/.5", 92, harm=[t2]); timp += [(BRIDGE + b, q, m, 74 + 6 * b) for b, q, m in ((4, 0, 42), (4, 2, 38), (5, 0, 45), (5, 2, 40), (6, 0, 47), (6, 2, 43), (7, 0, 49), (7, 2, 40), (7, 2.5, 40), (7, 3, 40), (7, 3.25, 40), (7, 3.5, 40), (7, 3.75, 40))]
    # the solo: guitar, then the trumpets, then everybody
    tune([tw], SOLO, "A5^/.75 G5/.25 E5/.5 C#5/.25 D5/.25 G5^/.5 E5/.25 D5/.25 C5/.5 E5/.5 | F#5^/.5 A5/.25 F#5/.25 D5/.25 E5/.25 F#5/.5 A5/.25 G5/.25 F5/.25 D5/.25 C5/.25 A4/.25 C5/.5 | E5^~/2 G5^~/2 | F#5/.5 D5/.5 A5^/1 F#5/.25 A#5/.25 C#6/.25 E6/.25 C#6~/1", 116); tune([t1, xy], SOLO + 2, "C#6/.25 B5/.25 A5/.25 B5/.25 C#6!/.5 E5/.5 C6/.25 B5/.25 G5/.25 B5/.25 C6!/.5 G5/.5 | D6/.25 C#6/.25 B5/.25 C#6/.25 D6!/.5 A5/.5 F#5/.25 A#5/.25 C#6/.25 A#5/.25 C#6!/.5 E6!/.5", 110, harm=[t2]); tune(fd, SOLO + 2, "E6/.25 D6/.25 C#6/.25 D6/.25 E6/.5 A5/.5 E6/.25 D6/.25 C6/.25 D6/.25 E6/.5 C6/.5 | F#6/.25 E6/.25 D6/.25 E6/.25 F#6/.5 D6/.5 A#5/.25 C#6/.25 E6/.25 C#6/.25 F#6~/1", 108); tune(tb, SOLO, "A3!/.5 E3/.5 C#4/.5 A3/.5 C4!/.5 G3/.5 E4/.5 C4/.5 | D4!/.5 A3/.5 F#3/.5 A3/.5 F3!/.5 A3/.5 C4/1 | A3!/.5 E3/.5 C#4/.5 A3/.5 C4!/.5 G3/.5 E4/.5 C4/.5 | D4!/1 A3/1 F#3/.5 A#3/.5 C#4%/1", 108); [sp.n(SOLO + b, q, m, .2, 96) for b in (0, 1) for q in (.5, 1.5, 2.5, 3.5) for m in tri(at(SOLO + b, q), 67, 3)]
    # ---- play it
    from concurrent.futures import ProcessPoolExecutor
    global PARTS; PARTS = P; todo = [k for k in P if P[k].ev]; R = {}
    with ProcessPoolExecutor(int(os.environ.get("JOBS", 3))) as ex: R = {k: r for k, r in ex.map(play, sorted(todo, key=lambda k: str(P[k].inst)), chunksize=2)}
    pan = lambda x, p: np.vstack([x * np.cos((p + 1) * np.pi / 4), x * np.sin((p + 1) * np.pi / 4)]) * 1.414; mono = lambda k: R[k][""].mean(0); wr = lambda f, x: f(np.concatenate([x[..., -8192:], x], -1))[..., 8192:]
    for k in D: BUS[k] = {}; BUS[k] = R["d_" + k]
    K, S_, H_, C_, T_ = (R["d_" + k] for k in ("kick", "snare", "hats", "cym", "toms")); cl_ = K["cl"]; BUS["kick"] = np.tanh(1.5 * (cl_ + .8 * wr(lambda x: bp(x, 45, 95, 1), cl_) + .45 * wr(lambda x: hp(x, 2500, 1), cl_))) + .25 * K["oh"]
    sn = S_["cl"] + .30 * S_.get("btm", 0); BUS["snare"] = np.tanh(1.3 * (sn + .5 * wr(lambda x: bp(x, 160, 260, 1), sn) + .35 * wr(lambda x: hp(x, 4000, 1), sn))) + .45 * S_["oh"]; BUS["toms"] = np.tanh(1.4 * (T_["cl"] + .5 * wr(lambda x: bp(x, 70, 160, 1), T_["cl"]))) + .4 * T_["oh"]; BUS["cym"] = wr(lambda x: hp(x, 260), C_["oh"] * .8 + H_["cl"] * .34 + H_["oh"] * .4)
    pc = np.zeros((2, N)); pv = lambda f: Kit_raw(V_ + "/Percussion/" + f)
    for i, (b, q, v) in enumerate(tamb): put_(pc, bt(b, q) + rng.normal(0, .004), pv(f"Tamb1-Hit_v{2 if v > 85 else 1}_rr{1 + i % 2}_Sum.wav"), v / 100 * .45, .45)
    for b, q in clap: [put_(pc, bt(b, q) + abs(rng.normal(0, .009)), np.vstack([handclap()] * 2), .30, p) for p in (-.6, -.25, .2, .55)]
    for b, q, m, v in timp: put_(pc, bt(b, q), timpani(m, v), v / 100 * 1.0, -.1)
    put_(pc, bt(0, 0), pv("gongHit_f.wav"), .7, .1); put_(pc, bt(V1) - 1.9, pv("susCymb1-cresc-Short_v1.wav"), .0, .2); [put_(pc, bt(b) - 2.6, pv("susCymb1-cresc-Median_v1.wav")[:, :sm(3.2)], .6, .2) for b in (C1, C2, SOLO, C3)]; [put_(pc, bt(b, q), pv(f"Claves1_Hit_v3_rr{1 + i % 2}_Sum.wav"), .30, .6) for b in range(BRK, BRK + 4) for i, q in enumerate((0, .5, .75, 1, 1.5, 2, 2.5, 2.75, 3, 3.25, 3.5, 3.75))]; [put_(pc, bt(b, q), pv(f"Cowbell1_Hit_v3_rr{1 + q % 2}_Sum.wav"), .30, -.4) for b in range(SOLO, SOLO + 4) for q in range(4)]
    BUS["perc"] = pc; b_ = mono("bass"); b_ = b_ / np.percentile(np.abs(b_), 99.5); BUS["bass"] = pan(np.tanh(1.3 * wr(lambda x: lp(x, 300), b_)) + .60 * wr(lambda x: lp(hp(os4(lambda z: np.tanh(5 * z), x), 300), 3800), b_) + .25 * wr(lambda x: hp(x, 1200, 1), b_), 0) * .8
    BUS["gtrL"] = pan(amp(R["gl"][""], 11, 90, 5200, 2.0), -.88); BUS["gtrR"] = pan(amp(R["gr"][""], 8, 100, 5800, 1.4), .88); BUS["mute"] = pan(amp(R["ml"][""], 7, 85, 4800, 1.6), -.70) + pan(amp(R["mr"][""], 9, 85, 4400, 2.0), .70); BUS["clean"] = pan(amp(R["clean"][""], 1.4, 180, 7500, .6), .50); BUS["twang"] = pan(trem(amp(R["twang"][""], 2.6, 140, 6800, .9), 6.25, .32), .18)
    top = lambda x: x / (np.percentile(np.abs(x), 99.8) + 1e-9)
    for k in ("nylon", "piano", "tptM", "tbn", "tuba", "horn", "vln", "vla", "vc", "spic", "pizz", "trem", "fiddle", "cpizz", "glock", "xylo"): BUS[k] = top(R[k][""])
    BUS["tpt"] = top(R["tpt1"][""] + R["tpt2"][""])
V_ = os.environ.get("VSCO", "/home/user/sgossner/vsco-2-ce")
def Kit_raw(f):
    from sampler import Kit
    return Kit.raw(f, 5.0)
def put_(b, t, x, g, p=0.0): a = (p + 1) * np.pi / 4; ix = (sm(t) + np.arange(x.shape[1])) % N; b[0][ix] += x[0] * g * np.cos(a) * 1.414; b[1][ix] += x[1] * g * np.sin(a) * 1.414
def handclap(): n = sm(.22); t = T(n); y = sum((t >= a) * bp(noise(n), 900 + 300 * rng.random(), 3400) * np.exp(-np.maximum(0, t - a) / d) * g for a, d, g in ((0, .004, .7), (.009, .004, .8), (.019, .035, 1.0))); return end(y / np.abs(y).max())
TIMP = {1: 41.5, 2: 46.8, 3: 49.5, 4: 52.4, 5: 54.6}      # what the five drums are tuned to (their principal mode; the fifth above it rings louder)
def timpani(m, v):      # the nearest one, retuned
    from scipy.ndimage import map_coordinates
    k = min(TIMP, key=lambda k: abs(TIMP[k] - m)); x = Kit_raw(f"{V_}/Percussion/Timpani/Timpani{k}_Hit_v3_rr{1 + int(rng.integers(0, 2))}_Sum.wav"); r = 2 ** ((m - TIMP[k]) / 12); n = min(int(x.shape[1] / r) - 2, sm(1.6)); y = np.stack([map_coordinates(c, [np.arange(n) * r], order=1) for c in x]); y[:, -4000:] *= np.linspace(1, 0, 4000); return y
PARTS = {}; ORCH = [None, None]
def play(k):      # one instrument, start to finish; kept in WORK/cache/<part>.*.flac until its notes change
    P_ = PARTS[k]; h = hashlib.md5(repr([(round(t, 4), round(d, 4), m, round(v, 1), None if x is None else [round(x(d)(u), 2) for u in (0, .05, .2, .3, d)]) for t, d, m, v, x in P_.ev] + [str(P_.inst), P_.pan, P_.wide, N]).encode()).hexdigest()[:12]; D_ = f"{W}/cache"; os.makedirs(D_, exist_ok=True); f = f"{D_}/{k}.json"
    if os.path.exists(f):
        j = json.load(open(f))
        if j["h"] == h: return k, {m: sf.read(f"{D_}/{k}.{i}.flac")[0].T * g for i, (m, g) in enumerate(j["m"])}
    if ORCH[0] is None: ORCH[0] = orchestra(); ORCH[1] = drums()
    o = P_.render(*ORCH); L = []
    for i, (m, x) in enumerate(o.items()): g = float(np.abs(x).max() + 1e-9); sf.write(f"{D_}/{k}.{i}.flac", x.T / g, SR, subtype="PCM_24"); L.append((m, g))
    json.dump({"h": h, "m": L}, open(f, "w")); print("played", k, len(P_.ev), "notes", flush=True); return k, o

def clang(d=1.6): n = sm(d); t = T(n); return end(np.tanh(1.6 * (sum(g * np.sin(2 * np.pi * f * t + p) * np.exp(-t / x) for f, g, x, p in ((187, .9, .5, 0), (311, .7, .42, 1), (523, .6, .35, 2), (877, .5, .25, 3), (1430, .35, .16, 4), (2210, .25, .10, 5))) + 1.6 * bp(noise(n), 300, 5000) * np.exp(-t / .02) + .8 * lp(noise(n), 160) * 5 * np.exp(-t / .12))), .2)
def gulp(): n = sm(.34); t = T(n); f = np.interp(t, [0, .05, .13, .20, .34], [420, 260, 560, 210, 150]); return end(np.tanh(2 * (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-((t - .10) / .07) ** 2) + .4 * bp(noise(n), 300, 1500) * np.exp(-t / .02) + .7 * np.sin(2 * np.pi * np.cumsum(f * .5) / SR) * np.exp(-((t - .20) / .05) ** 2))))
def burp(d=.7): n = sm(d); t = T(n); u = t / d; f = 82 * (1 + .25 * np.sin(np.pi * u)) * (1 + .12 * lp(noise(n), 35) * 18); y = np.tanh(3 * saw(f, n)) * (1 + .6 * np.clip(lp(noise(n), 50) * 9, -1, 1)); return end(np.tanh(2 * (bp(y, 300, 700, 1) + .7 * bp(y, 800, 1300, 1))) * np.interp(u, [0, .06, .7, 1], [0, 1, .7, 0]))
def churchbell(d=3.2, f=196.0): n = sm(d); t = T(n); return end(sum(g * np.sin(2 * np.pi * f * r * t) * np.exp(-t / x) for r, g, x in ((.5, .5, 2.0), (1, .8, 1.5), (1.19, .6, 1.1), (1.5, .4, .9), (2, .7, .8), (2.67, .3, .4), (4.1, .2, .2))) * .5 + .3 * bp(noise(n), 1500, 6000) * np.exp(-t / .01), .4)
def thunder(d=3.4): n = sm(d); t = T(n); return end(np.tanh(3 * (lp(noise(n), 220) * 7 * (np.exp(-t / .9) + .7 * np.exp(-((t - .7) / .35) ** 2)) + bp(noise(n), 600, 5000) * np.exp(-t / .05) * .8)), .8)
def wood(): n = sm(.5); t = T(n); return end(np.tanh(2 * (sum(np.sin(2 * np.pi * f * t) * np.exp(-t / x) for f, x in ((190, .06), (330, .05), (710, .03))) + 1.4 * bp(noise(n), 500, 5000) * np.exp(-t / .03) + sum((t >= a) * bp(noise(n), 900, 4000) * np.exp(-np.maximum(0, t - a) / .012) * .7 for a in (.07, .13, .24, .33)))))
def gags():
    A = lambda b, q, x, g=1.0, pan=0.0: add("fx", bt(b, q), x, g, pan)
    A(0, 0, boom(1.6), .8); A(3, 2.5, gun(), .7, .2)
    A(V1 + 1, 2.95, spit(), .9, .25); A(V1 + 2, 1.95, ching(), .6, .3); A(V1 + 3, 3.0, punch(), .7, -.3); A(V1 + 3, 3.4, glass(), .35, -.4)
    A(V1 + 5, 2.95, rack(), .9, .2); A(V1 + 6, 2, splat(), .8, -.2); A(V1 + 7, 2.95, rev(.55), .8, -.2); A(V1 + 7, 3.35, horn(.30), .5, .3)
    for c in (C1, C2, C3):
        for q in (0, 2): A(c, q + 1.0, punch(1.2), .8, .2); A(c + 4, q + 1.0, punch(1.2), .8, -.2)
        A(c + 5, 3.0, glass(), .5, .5); A(c + 7, 2.0, gun(.7), .7, -.3); A(c + 7, 2.75, gun(.7), .7, .3)
        if c != C3: [A(c + 2 + int(q // 4), q % 4, bells(), .7 if q % 1 == 0 else .4, -.5 + .1 * (q % 8)) for q in np.arange(0, 8, .5)]; A(c + 3, 2.95, fart(.42, 92, 58), 1.15); A(c + 3, 3.75, splat(.35), .9)
    A(C3 + 2, .02, clang(), .8, -.3); A(C3 + 3, 2.98, gulp(), 1.2, .1); A(C3 + 3, 3.35, burp(.42), .8, .1)
    A(BRK, 0, boom(1.4), .8); A(BRK + 1, 2.6, whoosh(.5), .5); A(BRK + 2, .4, barf(1.45), 1.2)
    A(V2 + 1, 2.75, barf(.5, 135), .9, .2); A(V2 + 3, 2.95, knock(), 1.0, .1); A(V2 + 3, 3.4, knock(), 1.0, .1); A(V2 + 5, 2.6, trickle(1.6), .40, -.3); A(V2 + 7, 2.95, whimper(), .75, .2); A(V2 + 7, 3.55, ching(), .4, -.3)
    A(BRIDGE, 0, thunder(), .55, .2); A(BRIDGE + 3, .5, ching(), .45, .3); A(BRIDGE + 5, 2.6, fart(.62, 104, 48), 1.25); A(BRIDGE + 5, 3.75, splat(.4), .8); A(BRIDGE + 6, 0, churchbell(), .40, -.3); A(BRIDGE + 7, 3.0, whoosh(.38), .5)
    for b, q, x, g, p in ((0, 0, wood(), .9, -.2), (0, 1, punch(), .8, .4), (0, 2.5, glass(), .6, .5), (0, 3, punch(1.2), .8, -.4), (1, 1, punch(), .8, .1), (1, 2, wood(), .8, .5), (1, 3, glass(), .7, -.5), (2, 1, punch(1.2), .8, .3), (2, 2, gun(.6), .5, -.5), (2, 3, wood(), .8, .2), (3, 0, punch(1.2), .8, -.2), (3, 1, glass(), .6, .5), (3, 2.5, whimper(), .5, .1)): A(SOLO + b, q, x, g, p)

# ---- the singer
LINES = {k: b + 2 * i for p, b in (("v", V1), ("c", C1), ("w", V2), ("b", BRIDGE), ("d", C3)) for i, k in enumerate(p + str(j) for j in (1, 2, 3, 4))}
LI = .12; PK = .5 * BEAT      # each clip starts LI before its pickup, which is half a beat before the bar
def shifts(n, y, bar, harm=0):      # semitones to move every 5 ms: onto the written note, and from there to the harmony note (harm = +1 above, -1 below)
    import pyworld as pw
    from soulx_meta_title import LINES as TX
    f0, t = pw.harvest(y, SR, f0_floor=60, f0_ceil=700, frame_period=5.0); o = np.zeros(len(t)); p = LI; q = -.5
    for w, x, *_ in TX[n][1]:
        for d, m in (x if w else [(x, 0)]):
            if w:
                k = (t >= p) & (t < p + d * BEAT); c = k & (t > p + .22 * d * BEAT) & (t < p + .92 * d * BEAT) & (f0 > 0); e = m - (69 + 12 * np.log2(np.median(f0[c]) / 440)) if c.sum() > 3 else 0.0; e = e if abs(e) < 3 else 0.0; hq = q if q >= 0 else 0
                o[k] = e * .92 + ((near(m, at(bar, hq + .01), harm) - m) if harm else 0)
            p += d * BEAT; q += d
    k = np.hanning(11); return np.convolve(np.pad(o, 5, mode="edge"), k / k.sum(), "valid")
def warp(y, form, semi=0.0):                 # WORLD: move the formants (and the pitch: a number, or one for every 5 ms) without touching the timing. Kept in WORK/cache, so a remix is quick
    f = f"{W}/cache/{hashlib.md5(y.tobytes() + np.asarray(semi, float).round(3).tobytes()).hexdigest()[:16]}_{form}.npy"
    if not os.path.exists(f): os.makedirs(W + "/cache", exist_ok=True); np.save(f, _warp(y, form, semi).astype(np.float32))
    return np.load(f).astype(np.float64)
def _warp(y, form, semi):
    import pyworld as pw
    y = y.astype(np.float64); f0, t = pw.harvest(y, SR, f0_floor=60, f0_ceil=700, frame_period=5.0); sp = pw.cheaptrick(y, f0, t, SR); ap = pw.d4c(y, f0, t, SR); k = sp.shape[1]; ix = np.minimum(np.arange(k) / form, k - 1); semi = semi if np.ndim(semi) == 0 else np.resize(np.pad(semi, (0, max(0, len(f0) - len(semi))), mode="edge"), len(f0))
    i = ix.astype(int); u = ix - i; j = np.minimum(i + 1, k - 1); q = lambda M: M[:, i] * (1 - u) + M[:, j] * u; return pw.synthesize(f0 * 2 ** (semi / 12), np.ascontiguousarray(q(sp)), np.ascontiguousarray(q(ap)), SR, 5.0)[:len(y)]
def load(n, d="sing"):
    f = f"{W}/{d}/{n}.wav"; y, sr = sf.read(f if os.path.exists(f) else f"{W}/sing/{n}.wav"); y = y if y.ndim == 1 else y.mean(1); y = resample_poly(y, SR, sr) if sr != SR else y
    e = np.sqrt(np.convolve(y ** 2, np.ones(882) / 882, "same")); return y / np.percentile(e[e > e.max() * .1], 90) * .2
def level(y): e = np.sqrt(np.maximum(lp(y ** 2, 12, 1), 1e-9)); g = np.minimum(4, (.16 / np.maximum(e, .02)) ** .6); return y * g
def sing():
    lip = np.zeros(N); only = [n for n in LINES if os.path.exists(f"{W}/sing/{n}.wav")]
    for n in only:
        b = LINES[n]; ch_ = n[0] in "cd"; raw = level(load(n)); y = warp(raw, .93, shifts(n, raw, b)); m = min(len(y), sm(2 * BAR + LI + .05)); cut = lambda z: end(hp(z[:m].copy(), 90), .04)
        for off in ((0, C2 - C1) if n[0] == "c" else (0,)):
            t0 = bt(b + off) - PK - LI; main = cut(y); add("vox", t0, main, 1.0); i = (sm(t0) + np.arange(len(main))) % N; lip[i] += main
            if ch_:            # the whole bar joins in, whether they know the tune or not
                r2 = level(load(n, "dbl")); G = .42 if n[1] in "13" else .20; G *= 1.0 if off == 0 and n[0] == "c" else 1.25
                for form, semi, p, g in ((.84, -12, -.5, 1.0), (1.02, .14, .65, .8), (.90, -.16, -.7, .8)): add("gang", t0 + .014 * (1 + abs(p) * 1.4), cut(warp(r2, form, semi)), G * g, pan=p)
            # the harmonies: a real take of the line moved to the third above and below, chord by chord
            g = {"c": .34, "d": .46, "b": .26, "w": .0, "v": .0}[n[0]] * (1.0 if off == 0 else 1.2)
            if n in ("b1", "b2"): g = 0.0
            if n in ("w4", "v4"): g = .22
            if g: r2 = level(load(n, "dbl")); [add("harm", t0 + dt, cut(warp(r2, form, shifts(n, r2, b, h))), g * k, pan=p) for h, form, p, dt, k in ((1, .98, -.55, .010, 1.0), (-1, .88, .55, .016, .9))]
    # the trailer voice: a big man in a small booth
    for n, b, q in (("n1", 0, 1.6), ("n2", 1, 2.4), ("n3", 2, 1.7), ("b1", BRK, 1.0), ("b2", BRK + 1, 1.0), ("b3", BRK + 3, .1)):
        f = f"{W}/nar/{n}.wav"
        if os.path.exists(f): y, sr = sf.read(f); y = resample_poly(y, int(SR * 1.06), int(sr)); y = warp(y, .90, -2.5); y /= np.abs(y).max(); y = y + .8 * hp(y, 2200, 1); y = np.tanh(2.0 * hp(y, 80)); add("nar", bt(b, q), end(y, .03), .55)
    return lip

def mixdown(lip):
    Z = lambda k: BUS.get(k, np.zeros((2, N))); wrap = lambda f, x: f(np.concatenate([x[:, -8192:], x], 1))[:, 8192:]; room = verb_ir(.42, 220, 8000, .006); plate = verb_ir(1.25, 320, 7500, .022); hall = verb_ir(2.1, 220, 5200, .035)
    vx = wrap(lambda x: x + .8 * hp(x, 2600, 1) - .40 * bp(x, 220, 420, 1), Z("vox")); vx = np.tanh(vx * 3.6) / 2.75; slap = np.roll(lp(vx, 3200), sm(.105), 1) * .16; nr = Z("nar"); talk = vx + nr; env = np.sqrt(np.maximum(wrap(lambda x: lp(x, 6, 1), talk ** 2).sum(0), 0)); vd = 1 - .34 * np.clip(env / .15, 0, 1)      # the band leans back when somebody opens his mouth
    # name: (level, high pass, room, plate, hall, how far it leans back)
    M = {"kick": (.50, 28, 0, 0, 0, 0), "snare": (.44, 90, .30, .16, 0, 0), "toms": (.44, 50, .25, .10, 0, 0), "cym": (.42, 260, 0, .05, 0, .6), "perc": (.40, 60, .15, .10, .10, .5), "bass": (.40, 34, 0, 0, 0, .3), "gtrL": (.170, 95, .18, 0, 0, 1.2), "gtrR": (.170, 95, .18, 0, 0, 1.2), "mute": (.115, 90, .15, 0, 0, 1.0), "clean": (.105, 200, .25, .08, 0, 1.0), "twang": (.185, 140, .15, .30, 0, 1.0),
         "nylon": (.24, 90, .20, .16, .05, .8), "piano": (.20, 60, .20, .10, 0, 1.0), "tpt": (.26, 180, .15, .20, .16, 1.1), "tptM": (.17, 220, .15, .20, .10, .9), "tbn": (.19, 80, .15, .12, .12, 1.0), "tuba": (.20, 40, .20, .05, 0, .5), "horn": (.13, 90, .1, .1, .30, 1.0), "vln": (.21, 190, .10, .12, .34, 1.1), "vla": (.13, 130, .10, .10, .30, 1.0), "vc": (.18, 60, .10, .10, .22, .8), "spic": (.105, 220, .15, .16, .16, 1.1), "pizz": (.15, 190, .15, .18, .12, .8), "cpizz": (.16, 60, .15, .10, .08, .6), "trem": (.14, 190, 0, .1, .35, 1.0), "fiddle": (.24, 190, .12, .22, .20, .8), "glock": (.075, 600, 0, .20, .25, .8), "xylo": (.105, 300, .2, .18, .1, .8), "fx": (.38, 30, .16, .12, 0, .2)}
    S = {}; send = [np.zeros((2, N)) for _ in range(3)]; ms = {"toms", "twang", "tpt", "fiddle", "nylon"}
    env_ = lambda pts: np.interp(np.arange(N) / SR / BAR, [p[0] for p in pts], [p[1] for p in pts]); intro = env_(((0, .72), (V1 - .02, .72), (V1, 1), (NB, 1)))      # the trailer voice comes first
    ride = {k: env_(((0, 1), (BRIDGE - .02, 1), (BRIDGE, 1.45), (BRIDGE + 4, 1.35), (SOLO, 1), (NB, 1))) for k in ("fiddle", "nylon")}; ride.update({k: env_(((0, 1), (SOLO - .02, 1), (SOLO, 1.4), (C3 - .02, 1.4), (C3, 1), (NB, 1))) for k in ("twang", "tpt")})
    for k, (g, lo, r1, r2, r3, dk) in M.items():
        x = wrap(lambda y: hp(y, lo), Z(k)) if k in BUS else None
        if x is None: print("missing", k); continue
        S[k] = x * g * vd ** dk * (1 if k in ("fx", "kick") else intro) * ride.get(k, 1)
        for i, w in enumerate((r1, r2, r3)): send[i] += w * S[k] if w else 0
    S["vox"] = (vx + slap) * 1.12; S["gang"] = Z("gang") * .50; hm = wrap(lambda x: hp(x, 180) + .5 * hp(x, 3000, 1), Z("harm")); S["harm"] = np.tanh(hm * 3) / 3 * .95; S["nar"] = nr * .95
    send[0] += .07 * vx + .5 * .5 * Z("gang"); send[1] += .12 * vx + .28 * S["harm"]; send[2] += .10 * nr; S["verb"] = sum(cconv(x, ir) for x, ir in zip(send, (room, plate, hall)))      # one room, one plate, one hall, shared by everybody
    dip = .55 * np.clip(env / .10, 0, 1)      # and his consonants get 1.1-4.5 kHz to themselves: the jokes have to be heard
    for k in S:
        if k not in ("vox", "gang", "harm", "kick", "nar", "bass"): S[k] = S[k] - dip * wrap(lambda x: bp(x, 1300, 3900, 1), S[k])
    # the words first (measured: a speech recogniser understands 85 % of the sung lines in the finished mix; it was 60 % before this)
    a_ = np.clip(np.sqrt(np.maximum(wrap(lambda x: lp(x, 6, 1), S["vox"] ** 2).sum(0), 0)) / .10, 0, 1); q = S["vox"] * 1.45; q = q + .5 * wrap(lambda x: bp(x, 2000, 5000, 1), q); S["vox"] = q - .3 * wrap(lambda x: bp(x, 200, 450, 1), q); S["harm"] *= .5; S["gang"] *= .6; S["verb"] *= 1 - .5 * a_
    for k in S:
        if k not in ("vox", "gang", "harm", "kick", "nar", "bass", "verb"): S[k] = S[k] * (1 - .25 * a_); S[k] = S[k] - .75 * a_ * wrap(lambda x: bp(x, 900, 4200, 1), S[k])
    pump = np.sqrt(np.maximum(wrap(lambda x: lp(x, 14, 1), S["kick"] ** 2).sum(0), 0)); S["bass"] = S["bass"] * (1 - .40 * np.clip(pump / (np.percentile(pump, 98) + 1e-9), 0, 1)); m = sum(S.values()); rm = lambda x: 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9); os.makedirs(W + "/stems", exist_ok=True); print("dB rms   " + " ".join(f"{n[:7]:>7s}" for n, _ in SEC))
    for k, v in S.items():
        print(f"{k:8s} " + " ".join(f"{rm(v[:, sm(bt(a)):sm(bt(e))]):7.1f}" for (_, a), e in zip(SEC, [x for _, x in SEC[1:]] + [NB])), f" peak {np.abs(v).max():.2f}")
        if "--stems" in sys.argv: sf.write(f"{W}/stems/{k}.flac", np.clip(v.T, -1, 1), SR)
    m = wrap(lambda x: hp(x, 28), m); e = np.sqrt(np.maximum(wrap(lambda x: lp(x, 8, 1), np.vstack([(m ** 2).sum(0)] * 2))[0], 1e-9)); g = np.minimum(1, (np.percentile(e, 55) / e) ** .34); m = m * g
    m *= 10 ** (-13.6 / 20) / np.sqrt((m ** 2).mean()); m = limit(m, .93); print("master rms %.1f peak %.2f" % (20 * np.log10(np.sqrt((m ** 2).mean())), np.abs(m).max())); return m
def limit(m, c, look=.0025, rel=.060):      # a look-ahead limiter: the peaks step aside instead of being squashed flat
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    m = np.sign(m) * np.where(np.abs(m) > .80, .80 + .55 * np.tanh((np.abs(m) - .80) / .55), np.abs(m)); a = np.abs(m).max(0); g = np.minimum(1, c / np.maximum(a, 1e-9)); w = sm(look) * 2 + 1; g = minimum_filter1d(g, w, mode="wrap"); k = np.exp(-64 / (rel * SR)); q = g[: len(g) // 64 * 64].reshape(-1, 64).min(1); o = np.empty_like(q); x = q[-200:].min()
    for i, v in enumerate(q): x = v if v < x else 1 - (1 - x) * k if x < v else x; x = min(x, v) if v < x else x; o[i] = x
    s = np.interp(np.arange(len(g)), np.arange(len(q)) * 64 + 32, o, period=len(g)); g = uniform_filter1d(np.minimum(g, s), w, mode="wrap"); return np.clip(m * g, -c, c)
def mouth(y):                                # [open 0..1 at 30 a second]
    b = sosfiltfilt(butter(3, [180, 1100], "band", fs=SR, output="sos"), y); h = SR // 30; n = N // h; e = np.sqrt((b[:n * h].reshape(n, h) ** 2).mean(1)); e /= np.percentile(e[e > e.max() * .08], 85); return [round(float(x), 2) for x in np.clip((e - .10) / .8, 0, 1) ** .7]

if __name__ == "__main__":
    import time; t0 = time.time(); band(); print('band %.0f s' % (time.time() - t0), flush=True); gags(); dry = "--dry" in sys.argv; lip = np.zeros(N) if dry else sing(); m = mixdown(lip); sf.write(W + ("/dry.wav" if dry else "/title.wav"), m.T.astype(np.float32), SR)
    if not dry:
        from soulx_meta_title import LINES as TX
        os.makedirs(ROOT + "/audio/title", exist_ok=True); os.system(f'ffmpeg -y -loglevel error -i "{W}/title.wav" -c:a libvorbis -q:a 6 "{ROOT}/audio/title/piece_of_shit.ogg"')
        import master_title_song; master_title_song.master(f"{ROOT}/audio/title/piece_of_shit.ogg")      # the clarity/level master pass (EQ + headroom)
        json.dump({"song": "Piece of Shit", "bpm": BPM, "bars": NB, "length": N / SR, "sections": dict(SEC),
                   "lines": sorted([[round(bt(b + o), 3), n, TX[n][0]] for n, b in LINES.items() for o in ((0, C2 - C1) if n[0] == "c" else (0,))]), "mouth_fps": 30, "mouth": mouth(lip)}, open(ROOT + "/data/data_title.json", "w"))
    print("DONE", N / SR)

"""Title song "Piece of Shit": A, 150 BPM, 40 bars that loop. Cowpunk: a real kit, bass, piano and two guitars through a broken amp; he sings it dead serious.
Usage: python3 build_title_song.py WORK [--dry | --narrator]  (WORK/sing/<line>.wav = the chosen SoulX takes, see soulx_meta_title.py; --narrator only speaks WORK/nar/*.wav, the trailer voice: run it once first, needs Piper and tools/models)
Writes godot/hula/audio/title/piece_of_shit.ogg, godot/hula/data/data_title.json (sections, lyric times, mouth track) and WORK/stems/*.wav.
Form: intro 4 (trailer voice) | verse 8 | chorus 8 | break 4 (trailer voice) | verse 8 | chorus 8. title_card.gd reads the sections and lines from the json.
Instruments: FluidR3 GM (Frank Wen, MIT), played by fluidsynth; the amp, the room and every noise are made here."""
import hashlib, json, os, struct, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, sosfiltfilt, fftconvolve, resample_poly
SR = 44100; BPM = 150.0; BEAT = 60 / BPM; BAR = 4 * BEAT; NB = 40; N = int(round(NB * BAR * SR)); HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(HERE + "/../../godot/hula")
W = os.path.abspath(sys.argv[1]); rng = np.random.default_rng(69); SF2 = os.environ.get("SF2", "/usr/share/sounds/sf2/FluidR3_GM.sf2")
INTRO, V1, C1, BRK, V2, C2 = 0, 4, 12, 20, 24, 32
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
# ---- the players: notes go to fluidsynth twice round, and the second round (with the first one's tails) is kept
class Part:
    def __init__(s, prog, drum=False, seed=1): s.ev = []; s.prog = prog; s.drum = drum; s.r = np.random.default_rng(seed)
    def n(s, bar, q, m, d, v=100, j=.006, late=0.0): t = (bar * 4 + q) * BEAT + late + s.r.normal(0, j); s.ev.append((t, d * BEAT, int(m), int(np.clip(v + s.r.normal(0, 5), 1, 127))))
    def play(s, name, gain=.6):
        L = NB * BAR; tk = lambda t: int(round(t / BEAT * 480)); ch = 9 if s.drum else 0; e = []; base = os.path.join(W, "midi"); os.makedirs(base, exist_ok=True)
        for k in range(3):
            for t, d, m, v in s.ev: a = max(0, tk(t + k * L + .1)); e += [(a, 1, bytes([0x90 | ch, m, v])), (a + max(20, tk(d)), 0, bytes([0x80 | ch, m, 0]))]
        e.sort(); vl = lambda x: bytes([(x >> 7 * i & 127) | (128 if i else 0) for i in range(4 if x >> 21 else 3 if x >> 14 else 2 if x >> 7 else 1)][::-1]); b = b"\x00\xff\x51\x03" + int(6e7 / BPM).to_bytes(3, "big") + b"\x00" + bytes([0xC0 | ch, s.prog]); last = 0
        for t, _, x in e: b += vl(t - last) + x; last = t
        b += b"\x00\xff\x2f\x00"; f = f"{base}/{name}"; open(f + ".mid", "wb").write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(">I", len(b)) + b); subprocess.run(["fluidsynth", "-ni", "-R", "0", "-C", "0", "-g", str(gain), "-r", str(SR), "-F", f + ".wav", SF2, f + ".mid"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        y, _ = sf.read(f + ".wav"); a = sm(L + .1); y = y[a:a + N].T; return y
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
def cconv(x, ir): y = fftconvolve(x, ir, axes=1); o = np.zeros((2, N)); [o.__setitem__((slice(None), slice(0, c.shape[1])), o[:, :c.shape[1]] + c) for c in (y[:, k:k + N] for k in range(0, y.shape[1], N))]; return o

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
CH = {"A": 33, "D": 38, "E": 28, "G": 31, "C": 36}
VF = ["A", "A", "A", "A", "D", "D", "E", "E"]; CF = ["A", "D", "A", "E", "A", "D", "E", "A"]; FORM = ["A", "A", "A", ("C", "D")] + VF + CF + ["A", "A", "C", "D"] + VF + CF
bt = lambda b, q=0.0: b * BAR + q * BEAT
half = lambda b, h: FORM[b][h] if isinstance(FORM[b], tuple) else FORM[b]
sect = lambda b: "intro" if b < V1 else "verse" if b < C1 else "chorus" if b < BRK else "break" if b < V2 else "verse2" if b < C2 else "chorus2"
STOP = (11, 31)      # the last bar of each verse: everybody hits "truck" / "bone" and gets out of the way of the joke

def band():
    P = {k: Part(0, True, i) for i, k in enumerate(("kick", "snare", "cym", "toms", "perc"))}; bass, gl, gr, mu, tw, pn, hm = Part(34, seed=11), Part(27, seed=12), Part(25, seed=13), Part(28, seed=14), Part(27, seed=15), Part(3, seed=16), Part(22, seed=17); d = lambda k, b, q, m, v: P[k].n(b, q, m, .2, v, .003)
    def chord(p, b, q, r, dur, v, up=False): r += 12 if r < 33 else 0; [p.n(b, q, m, dur, v - 4 * i, .004, .007 * (2 - i if up else i)) for i, m in enumerate((r, r + 7, r + 12))]
    RIFF = [(0, 0), (.5, 0), (1, 3), (1.5, 0), (2, 5), (2.5, 0), (3, 6), (3.5, 5)]      # the evil one: A C D Eb
    for b in range(NB):
        s = sect(b); big = s.startswith("chorus"); r0 = CH[half(b, 0)]; end2 = s != "intro" and (b - {"verse": V1, "chorus": C1, "break": BRK, "verse2": V2, "chorus2": C2}.get(s, 0)) % 2 == 1; stop = b in STOP
        # drums
        if s == "intro":
            if b < 2: [d("toms", b, q, 41 if q % 2 == 0 else 43, 100 if q % 1 == 0 else 72) for q in np.arange(0, 4, .5)]; [d("kick", b, q, 36, 112) for q in (0, 2)]
            else: [d("kick", b, q, 36, 118) for q in (0, 1.5, 2)]; [d("snare", b, q, 38, 118) for q in (1, 3)]; [d("cym", b, q, 46 if b == 3 else 42, 92) for q in np.arange(0, 4, .5)]
            if b == 3: [d("snare", b, q, 38, 88 + 10 * i) for i, q in enumerate((2.5, 3, 3.25, 3.5, 3.75))]
        elif s.startswith("verse"):
            if stop: [d(k, b, q, m, 120) for k, m in (("kick", 36), ("snare", 38)) for q in (0, 2)]; d("cym", b, 0, 49, 96); d("cym", b, 2, 57, 100); [d("toms", b, q, m, 104 + 4 * i) for i, (q, m) in enumerate(((3, 48), (3.25, 47), (3.5, 45), (3.75, 41)))]
            else:
                [d("kick", b, q, 36, 116) for q in ((0, 2, 2.5) if s == "verse" else (0, 1.5, 2, 2.5))]
                for q in np.arange(0, 4, .5): acc = q in (1, 3); d("snare", b, q, 38, 118 if acc else (52 if q % 1 else 40))      # the train
                [d("cym", b, q, 42 if s == "verse" else 51, 84 if q % 1 == 0 else 62) for q in np.arange(0, 4, .5)]
                if end2: d("cym", b, 2, 49, 74); [d("snare", b, q, 38, v) for q, v in ((3.25, 74), (3.5, 96), (3.75, 88))]
        elif big:
            [d("kick", b, q, 36, 120) for q in ((0, .5, 2, 2.5) if b % 2 == 0 else (0, 1.5, 2.5))]; [d("snare", b, q, 38, 122) for q in (1, 3)]; [d("snare", b, q, 40, 96) for q in (1, 3)]; [d("cym", b, q, 46, 98) for q in range(4)]; [d("perc", b, q, 39, 96) for q in (1, 3)]
            if not end2: d("cym", b, 1 if (b - C1) % 4 == 0 else 0, 49 if b % 4 == 0 else 57, 108)
            if end2: [d("toms", b, q, m, 108) for q, m in ((3, 47), (3.5, 45), (3.75, 41))]
            if s == "chorus2": [d("perc", b, q, 54, 88 if q % 1 else 70) for q in np.arange(0, 4, .5)]
        else:      # break: half time, all the weight
            d("kick", b, 0, 36, 122); d("kick", b, .75, 36, 100); d("snare", b, 2, 38, 124); [d("cym", b, q, 46, 96) for q in range(4)]; d("cym", b, 0, 57, 104) if b % 2 == 0 else None
            if b == 23: [d("snare", b, q, 38, 84 + 7 * i) for i, q in enumerate((2.5, 2.75, 3, 3.25, 3.5, 3.75))]
        # bass and guitars
        if s in ("intro", "break"):
            lo = s == "intro" and b < 2
            for q, x in (RIFF if s == "intro" or b < 22 else [(q, 0) for q in np.arange(0, 4, .5)]):
                m = 33 + x if s == "intro" and b < 3 or s == "break" and b < 22 else CH[half(b, int(q // 2))]
                if b == 3 and q >= 2.5: continue
                bass.n(b, q, m, .42, 108)
                if not lo: [chord(p, b, q, m, .46, 108) for p in (gl, gr)]
                else: mu.n(b, q, m + 12, .3, 112)
            if b == 3: [chord(p, b, 2.5, 40 - 12, 1.2, 120) for p in (gl, gr)]; bass.n(b, 2.5, 28, 1.3, 112)
        elif s.startswith("verse"):
            if stop: [(chord(p, b, q, r0, .5 if q == 0 else .7, 122), bass.n(b, q, r0, .6, 116)) for q in (0, 2) for p in (gl, gr)]
            else:
                nxt = CH[half((b + 1) % NB, 0)]
                for q in np.arange(0, 4, .5):
                    m = r0 + (7 if q in (1, 3) else 0) if q % 1 == 0 else r0; m = r0 + {2.0: 7, 2.5: 7, 3.0: 9, 3.5: 10}.get(q, 0) if end2 or r0 == nxt else m; bass.n(b, q, m, .4, 108 if q % 1 == 0 else 92)
                    if q in (1, 3): chord(gl, b, q, r0, .3, 112, True); chord(gr, b, q, r0, .3, 112, True)
                    else: R_ = r0 + (12 if r0 < 33 else 0); [(p.n(b, q, R_ + 12, .22, 96 if q % 1 == 0 else 78), p.n(b, q, R_ + 19, .2, 80)) for p in (mu,)]
        else:
            for q in np.arange(0, 4, .5): bass.n(b, q, r0 + (12 if q == 3.5 else 0), .45, 114)
            pat = ((1, .9), (3, .9)) if (b - (C1 if s == "chorus" else C2)) % 8 in (0, 4) else ((0, 1.4), (1.5, .45), (2, 1.0), (3, .45), (3.5, .45)); [chord(p, b, q, r0, x, 118 if q == 0 else 106, q % 1 != 0) for q, x in pat for p in (gl, gr)]
        # piano: a drunk at the back of the bar who only knows the chorus
        if big or s == "verse2":
            up = [r0 % 12 + 60, r0 % 12 + 64, r0 % 12 + 67, r0 % 12 + 72]; up = [m - 12 if m > 74 else m for m in up]
            for q in np.arange(0, 4, .5): [pn.n(b, q, m, .3, (104 if q % 1 == 0 else 84) - (14 if s == "verse2" else 0), .008) for m in (up if big else up[1:3])] if not stop else None
            if big and end2: [pn.n(b, 2.0 + i * .25, m, .25, 104) for i, m in enumerate((81, 79, 76, 73, 69, 67, 64, 61))]
    # twang: the only thing in the intro with any dignity; answers him in the gaps
    T_ = lambda b, ns, v=104: [tw.n(b, q, m, dd, v) for q, dd, m in ns]
    T_(0, [(0, 1.5, 57), (1.5, .5, 60), (2, 2, 64)]); T_(1, [(0, 1, 63), (1, 1, 62), (2, .5, 60), (2.5, 1.5, 57)]); T_(2, [(0, 1.5, 69), (1.5, .5, 72), (2, 2, 76)]); T_(3, [(0, .5, 75), (.5, .5, 74), (1, 1, 72)])
    for v, up in ((V1, 0), (V2, 12)):
        for b, ns in ((1, [(3, .25, 64), (3.25, .25, 67), (3.5, .5, 69)]), (3, [(2.5, .5, 72), (3, .5, 69), (3.5, .5, 67)]), (5, [(3, .5, 74), (3.5, .5, 72)])): T_(v + b, [(q, dd, m + up) for q, dd, m in ns], 100)
    for c in (C1, C2):
        for b, ns in ((0, [(0, 2, 69), (2, 2, 73)]), (1, [(0, 2, 74), (2, 1, 78), (3, 1, 74)]), (2, [(0, 2, 73), (2, 2, 69)]), (3, [(0, 2, 71), (2, .5, 76), (2.5, .5, 74), (3, .5, 73), (3.5, .5, 71)]), (4, [(0, 2, 69), (2, 2, 73)]), (5, [(0, 2, 74), (2, 2, 78)]), (6, [(0, 1, 80), (1, 1, 78), (2, 1, 76), (3, 1, 74)]), (7, [(0, 2, 73), (2, .5, 69), (2.5, .5, 72), (3, .5, 73), (3.5, .5, 76)])): T_(c + b, ns, 92)
    T_(20, [(0, 1.5, 69), (1.5, .5, 72), (2, 2, 75)]); T_(21, [(0, 1.5, 74), (1.5, .5, 72), (2, 2, 69)])
    for b, ns in ((V2, [(0, 1.8, 76), (2, 1.6, 79)]), (V2 + 1, [(0, 1.5, 81), (2.5, .5, 79), (3, 1, 76)]), (V2 + 2, [(0, 1.8, 76), (2, 1.6, 74)]), (V2 + 3, [(0, 2, 72), (2.5, 1.5, 69)]), (V2 + 4, [(0, 3.5, 78)]), (V2 + 5, [(0, 1.5, 81), (2.5, 1.5, 78)]), (V2 + 6, [(0, 3.5, 80)])): [hm.n(b, q, m, dd, 96) for q, dd, m in ns]
    from concurrent.futures import ThreadPoolExecutor
    J = dict(P, bass=bass, gl=gl, gr=gr, mute=mu, twang=tw, piano=pn, harm=hm)
    with ThreadPoolExecutor(3) as ex: R = dict(zip(J, ex.map(lambda kv: kv[1].play(kv[0]), J.items())))
    pn_ = lambda x, p: np.vstack([x * np.cos((p + 1) * np.pi / 4), x * np.sin((p + 1) * np.pi / 4)]) * 1.3; mono = lambda x: x.mean(0)
    for k in P: x = R[k]; pk = np.percentile(np.abs(x[np.abs(x) > 1e-4]), 99.8) if (np.abs(x) > 1e-4).any() else 1; x = x / pk; BUS[k] = np.tanh(1.6 * x) if k in ("kick", "snare", "toms") else x * .7
    b_ = mono(R["bass"]); b_ /= np.percentile(np.abs(b_), 99.5); BUS["bass"] = pn_(lp(b_, 260) + .55 * lp(hp(os4(lambda z: np.tanh(6 * z), b_), 260), 3200), 0) * .8
    BUS["gtrL"] = pn_(amp(R["gl"], 16, 110, 4800), -.85); BUS["gtrR"] = pn_(amp(R["gr"], 11, 130, 5400, 1.2), .85); BUS["mute"] = pn_(amp(R["mute"], 5, 100, 3600, 1.5), -.25) + pn_(np.roll(amp(R["mute"], 7, 140, 3000, 2.5), sm(.011)), .55) * .7
    BUS["twang"] = pn_(trem(amp(R["twang"], 2.2, 160, 6000, .8), 6.25, .5), .3); BUS["piano"] = pn_(os4(lambda z: np.tanh(2 * z), mono(R["piano"]) / np.percentile(np.abs(R["piano"]), 99.8)), -.45); h = mono(R["harm"]); BUS["harm"] = pn_(amp(h, 4, 250, 5200, 1.5), .5)

def gags():
    A = lambda b, q, x, g=1.0, pan=0.0: add("fx", bt(b, q), x, g, pan)
    A(0, 0, boom(1.6), .8); A(3, 2.5, gun(), .7, .2)
    A(V1 + 1, 2.95, spit(), .9, .25); A(V1 + 2, 1.95, ching(), .6, .3); A(V1 + 3, 3.0, punch(), .7, -.3); A(V1 + 3, 3.4, glass(), .35, -.4)
    A(V1 + 5, 2.95, rack(), .9, .2); A(V1 + 6, 2, splat(), .8, -.2); A(V1 + 7, 2.3, rev(.72), .8, -.2); A(V1 + 7, 3.1, horn(.42), .55, .3)
    for c in (C1, C2):
        for q in (0, 2): A(c, q + 1.0, punch(1.2), .8, .2); A(c + 4, q + 1.0, punch(1.2), .8, -.2)
        [A(c + 2 + int(q // 4), q % 4, bells(), .8 if q % 1 == 0 else .5, -.5 + .1 * (q % 8)) for q in np.arange(0, 8, .5)]; A(c + 3, 2.85, fart(.42, 92, 58), 1.15); A(c + 3, 3.75, splat(.35), .9)
        A(c + 5, 3.0, glass(), .5, .5); A(c + 7, 2.0, gun(.7), .7, -.3); A(c + 7, 2.75, gun(.7), .7, .3)
    A(BRK, 0, boom(1.4), .8); A(BRK + 1, 2.6, whoosh(.5), .5); A(BRK + 2, .4, barf(1.45), 1.2)
    A(V2 + 1, 2.75, barf(.5, 135), .9, .2); A(V2 + 3, 2.9, knock(), 1.0, .1); A(V2 + 3, 3.4, knock(), 1.0, .1); A(V2 + 5, 2.6, trickle(1.6), .40, -.3); A(V2 + 7, 2.45, whimper(), .75, .2); A(V2 + 7, 3.55, ching(), .4, -.3)

# ---- the singer
LINES = {k: b + 2 * i for p, b in (("v", V1), ("c", C1), ("w", V2)) for i, k in enumerate(p + str(j) for j in (1, 2, 3, 4))}
def warp(y, form, semi=0.0):                 # WORLD: move the formants (and the pitch) without touching the timing. Kept in WORK/cache, so a remix is quick
    f = f"{W}/cache/{hashlib.md5(y.tobytes()).hexdigest()[:16]}_{form}_{round(semi, 2)}.npy"
    if not os.path.exists(f): os.makedirs(W + "/cache", exist_ok=True); np.save(f, _warp(y, form, semi).astype(np.float32))
    return np.load(f).astype(np.float64)
def _warp(y, form, semi):
    import pyworld as pw
    y = y.astype(np.float64); f0, t = pw.harvest(y, SR, f0_floor=60, f0_ceil=700, frame_period=5.0); sp = pw.cheaptrick(y, f0, t, SR); ap = pw.d4c(y, f0, t, SR); k = sp.shape[1]; ix = np.minimum(np.arange(k) / form, k - 1)
    i = ix.astype(int); u = ix - i; j = np.minimum(i + 1, k - 1); q = lambda M: M[:, i] * (1 - u) + M[:, j] * u; return pw.synthesize(f0 * 2 ** (semi / 12), np.ascontiguousarray(q(sp)), np.ascontiguousarray(q(ap)), SR, 5.0)[:len(y)]
def load(n):
    y, sr = sf.read(f"{W}/sing/{n}.wav"); y = y if y.ndim == 1 else y.mean(1); y = resample_poly(y, SR, sr) if sr != SR else y
    e = np.sqrt(np.convolve(y ** 2, np.ones(882) / 882, "same")); return y / np.percentile(e[e > e.max() * .1], 90) * .2
def level(y): e = np.sqrt(np.maximum(lp(y ** 2, 12, 1), 1e-9)); g = np.minimum(4, (.16 / np.maximum(e, .02)) ** .6); return y * g
def sing():
    lip = np.zeros(N); LI = .12; PK = .5 * BEAT      # each clip starts LI before its pickup, which is half a beat before the bar
    for n, b in LINES.items():
        ch = n[0] == "c"; y = warp(level(load(n)), .93); m = min(len(y), sm(2 * BAR + LI + .05)); cut = lambda z: end(hp(z[:m].copy(), 90), .04)
        for off in ((0, C2 - C1) if ch else (0,)):
            t0 = bt(b + off) - PK - LI; main = cut(y); add("vox", t0, main, 1.0); i = (sm(t0) + np.arange(m)) % N; lip[i] += main
            if ch:            # the whole bar joins in, whether they know the tune or not
                raw = level(load(n)); G = .42 if n in ("c1", "c3") else .20; G *= 1.0 if off == 0 else 1.25
                for form, semi, p, g in ((.84, -12, -.5, 1.0), (1.02, .14, .65, .8), (.90, -.16, -.7, .8), (1.10, -5 if n in ("c1", "c3") else 0, .3, .5)): add("gang", t0 + .014 * (1 + abs(p) * 1.4), cut(warp(raw, form, semi)), G * g, pan=p)
    # the trailer voice: a big man in a small booth
    for n, b, q in (("n1", 0, 1.6), ("n2", 1, 2.4), ("n3", 2, 1.7), ("b1", BRK, 1.0), ("b2", BRK + 1, 1.0), ("b3", BRK + 3, .1)):
        f = f"{W}/nar/{n}.wav"
        if os.path.exists(f): y, sr = sf.read(f); y = resample_poly(y, int(SR * 1.06), int(sr)); y = warp(y, .90, -2.5); y /= np.abs(y).max(); y = y + .8 * hp(y, 2200, 1); y = np.tanh(2.0 * hp(y, 80)); add("nar", bt(b, q), end(y, .03), .55)
    return lip

def mixdown(lip):
    Z = lambda k: BUS.get(k, np.zeros((2, N))); room = verb_ir(.50, 200, 7000, .008); hall = verb_ir(1.7, 250, 5000, .03); wrap = lambda f, x: f(np.concatenate([x[:, -8192:], x], 1))[:, 8192:]
    vx = wrap(lambda x: x + .9 * hp(x, 2600, 1) - .40 * bp(x, 220, 420, 1), Z("vox")); vx = np.tanh(vx * 4.2) / 3.0; slap = np.roll(lp(vx, 3200), sm(.105), 1) * .20; nr = Z("nar"); talk = vx + nr; env = np.sqrt(np.maximum(wrap(lambda x: lp(x, 6, 1), talk ** 2).sum(0), 0)); vd = 1 - .42 * np.clip(env / .15, 0, 1)      # the band leans back when somebody opens his mouth
    r = lambda k, w=.25: Z(k) + w * cconv(Z(k), room)
    S = {"kick": Z("kick") * .52, "snare": r("snare", .55) * .40, "toms": r("toms", .5) * .40, "cym": Z("cym") * .20 * vd, "perc": r("perc", .4) * .22,
         "bass": wrap(lambda x: hp(x, 36), Z("bass")) * .36, "gtrL": Z("gtrL") * .22 * vd ** 1.2, "gtrR": Z("gtrR") * .22 * vd ** 1.2, "mute": Z("mute") * .20 * vd, "twang": (Z("twang") + .5 * cconv(Z("twang"), hall)) * .20 * vd, "piano": r("piano", .3) * .17 * vd, "harm": (Z("harm") + .4 * cconv(Z("harm"), hall)) * .11 * vd ** 1.4,
         "fx": r("fx", .3) * .40, "vox": (vx + slap + .10 * cconv(vx, room)) * 1.12, "gang": r("gang", .5) * .55, "nar": (nr + .10 * cconv(nr, hall)) * .95}
    for k, g in (("toms", .6), ("twang", .5)): S[k][:, :sm(bt(V1))] *= g      # the trailer voice comes first
    dip = .62 * np.clip(env / .10, 0, 1)      # and his consonants get 1.1-4.5 kHz to themselves: the jokes have to be heard
    for k in S:
        if k not in ("vox", "gang", "kick", "nar"): S[k] = S[k] - dip * np.stack([sosfiltfilt(butter(1, [1100, 4500], "band", fs=SR, output="sos"), c) for c in S[k]])
    os.makedirs(W + "/stems", exist_ok=True); m = sum(S.values()); rm = lambda x: 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)
    for k, v in S.items(): print(f"{k:6s} intro {rm(v[:, :sm(bt(V1))]):6.1f} verse {rm(v[:, sm(bt(V1)):sm(bt(C1))]):6.1f}  chorus {rm(v[:, sm(bt(C1)):sm(bt(BRK))]):6.1f}  peak {np.abs(v).max():.2f}"); sf.write(f"{W}/stems/{k}.wav", v.T.astype(np.float32), SR)
    m = wrap(lambda x: hp(x, 30), m); e = np.sqrt(np.maximum(wrap(lambda x: lp(x, 8, 1), np.vstack([(m ** 2).sum(0)] * 2))[0], 1e-9)); g = np.minimum(1, (np.percentile(e, 55) / e) ** .40); m = m * g
    m *= 10 ** (-13.0 / 20) / np.sqrt((m ** 2).mean()); k = .60; a = np.abs(m); m = np.where(a > k, np.sign(m) * (k + (.93 - k) * np.tanh((a - k) / (.93 - k))), m); print("master rms %.1f peak %.2f" % (20 * np.log10(np.sqrt((m ** 2).mean())), np.abs(m).max())); return m
def mouth(y):                                # [open 0..1 at 30 a second]
    b = sosfiltfilt(butter(3, [180, 1100], "band", fs=SR, output="sos"), y); h = SR // 30; n = N // h; e = np.sqrt((b[:n * h].reshape(n, h) ** 2).mean(1)); e /= np.percentile(e[e > e.max() * .08], 85); return [round(float(x), 2) for x in np.clip((e - .10) / .8, 0, 1) ** .7]

if __name__ == "__main__":
    band(); gags(); dry = "--dry" in sys.argv; lip = np.zeros(N) if dry else sing(); m = mixdown(lip); sf.write(W + ("/dry.wav" if dry else "/title.wav"), m.T.astype(np.float32), SR)
    if not dry:
        from soulx_meta_title import LINES as TX
        os.makedirs(ROOT + "/audio/title", exist_ok=True); os.system(f'ffmpeg -y -loglevel error -i "{W}/title.wav" -c:a libvorbis -q:a 5 "{ROOT}/audio/title/piece_of_shit.ogg"')
        import master_title_song; master_title_song.master(f"{ROOT}/audio/title/piece_of_shit.ogg")      # the clarity/level master pass (EQ + headroom)
        json.dump({"song": "Piece of Shit", "bpm": BPM, "bars": NB, "length": N / SR, "sections": {"intro": INTRO, "verse": V1, "chorus": C1, "break": BRK, "verse2": V2, "chorus2": C2},
                   "lines": sorted([[round(bt(b + o), 3), n, TX[n][0]] for n, b in LINES.items() for o in ((0, C2 - C1) if n[0] == "c" else (0,))]), "mouth_fps": 30, "mouth": mouth(lip)}, open(ROOT + "/data/data_title.json", "w"))
    print("DONE", N / SR)

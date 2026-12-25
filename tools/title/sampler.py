"""A small sampler for the title song: real recorded instruments (all CC0), no GM soundfont. Every note picks the nearest recorded pitch, the right loudness layer and a different take each time.
Libraries (cloned read-only, see STATE_title_v4.md for how): $SMP or the defaults below. VSCO 2 CE by Versilian Studios; Growlybass, Black And Green Guitars, Big Rusty Drums by Karoryfer; Spanish Classical Guitar by FreePats."""
import glob, os, re, numpy as np, soundfile as sf
from scipy.ndimage import map_coordinates, spline_filter1d
from scipy.signal import resample_poly
SR = 44100; V = os.environ.get("VSCO", "/home/user/sgossner/vsco-2-ce"); BASS = os.environ.get("GROWLY", "/home/user/sfzinstruments/karoryfer.growlybass"); GTR = os.environ.get("BGG", "/tmp/pw/sfz/guit/Samples"); DR = os.environ.get("RUSTY", "/home/user/sfzinstruments/karoryfer.big-rusty-drums/Samples"); SN = os.environ.get("RUSTY_SN", "/tmp/pw/sfz/rusty/Samples"); NY = os.environ.get("NYLON", "/tmp/pw/sfz/sp/SpanishClassicalGuitar-SFZ+FLAC-20190618/samples")
PC = {"c": 0, "db": 1, "c#": 1, "d": 2, "eb": 3, "d#": 3, "e": 4, "f": 5, "gb": 6, "f#": 6, "g": 7, "ab": 8, "g#": 8, "a": 9, "bb": 10, "a#": 10, "b": 11}
def nn(s): m = re.fullmatch(r"([A-Ga-g][#b]?)(-?\d)", s); return PC[m[1].lower()] + 12 * (int(m[2]) + 1)      # "A4" -> 69
def find(pat, octv=0, layers=None):      # files named ..._<note><octave>_<layer>_rr<n>: [(midi, layer rank, file)]
    o = []
    for f in sorted(glob.glob(pat)):
        b = os.path.basename(f); m = re.search(r"(?:^|_)([A-Ga-g][#b]?)(\d)(?=_|\.)", b);
        if not m: continue
        l = re.search(r"_(v\d+|pp|p|mp|mf|ff|f|dyn\d)(?=_|\.)", b[m.end():]) or re.search(r"_(v\d+)_", b); l = l[1] if l else "f"
        if layers and l not in layers: continue
        o.append((PC[m[1].lower()] + 12 * (int(m[2]) + 1 + octv), l, f))
    if not o: return []      # local: library not present (instrument unused)
    rank = {k: i for i, k in enumerate(sorted({x[1] for x in o}, key=lambda k: (["pp", "p", "mp", "mf", "f", "ff"].index(k) if k in ("pp", "p", "mp", "mf", "f", "ff") else int(re.sub(r"\D", "", k)))))}; return [(m, rank[l], f) for m, l, f in o]
CACHE = {}
def load(f, midi=None, keep=7.0, onset=.18):      # -> (spline coefficients 2 x n, onset sample, cents it is off)
    if f in CACHE: return CACHE[f]
    y, sr = sf.read(f, always_2d=True); y = y[:int(keep * sr)].T; y = np.vstack([y, y]) if len(y) == 1 else y[:2]; y = resample_poly(y, SR, sr, axis=1) if sr != SR else y; e = np.abs(y).max(0); on = int(np.argmax(e > e.max() * onset)); w = int(.05 * SR); p = np.convolve((y[:, on:on + 3 * SR] ** 2).mean(0), np.ones(w) / w, "valid"); y = y / (np.sqrt(p.max() if len(p) else 1) + 1e-9) * .2; c = 0.0
    if midi is not None:      # how far the recording itself is out of tune
        z = y.mean(0)[on + int(.10 * SR):on + int(1.1 * SR)]; z = z if len(z) > .15 * SR else y.mean(0)[on:]; n = 1 << 18; F = np.abs(np.fft.rfft(z * np.hanning(len(z)), n)); f0 = 440 * 2 ** ((midi - 69) / 12); g = np.arange(-.6, .601, .02); s = [sum(np.interp(f0 * 2 ** (x / 12) * k * n / SR, np.arange(len(F)), F) / F.max() / k ** .3 for k in range(1, 7) if f0 * k < 6000) for x in g]; c = float(g[int(np.argmax(s))]); c = c if abs(c) < .56 else 0.0
    CACHE[f] = (np.stack([spline_filter1d(q, 3) for q in y]).astype(np.float32), on, c); return CACHE[f]
class Inst:
    """zones [(midi, layer, file)]; rel = release seconds; pre = how much of the attack may sound before the beat."""
    def __init__(s, zones, rel=.08, pre=.0, tune=True, atk=.002, curve=1.3, bright=0): s.z = zones; s.rel = rel; s.pre = pre; s.tune = tune; s.atk = atk; s.curve = curve; s.rr = {}; s.L = 1 + max([l for _, l, _ in zones], default=0)
    def pick(s, m, v):
        l = min(int(v / 127.01 * s.L), s.L - 1); ls = sorted({x for _, x, _ in s.z}, key=lambda x: abs(x - l)); q = min({a for a, _, _ in s.z}, key=lambda a: (abs(a - m), a));
        for l in ls:
            c = [f for a, b, f in s.z if a == q and b == l]
            if c: k = s.rr.get((q, l), -1) + 1; s.rr[(q, l)] = k; return q, c[k % len(c)]
    def note(s, m, d, v, bend=None):      # bend(t) in semitones. -> (2 x n, samples before the beat)
        q, f = s.pick(m, v); C, on, c = load(f, q if s.tune else None); r = 2 ** ((m - q - c) / 12); pre = min(on, int(s.pre * SR * r)); n = int((d + s.rel) * SR + pre / r); k = np.full(n, r);
        if bend is not None: k = k * 2 ** (np.array([bend(x) for x in (np.arange(0, n, 64) - pre / r) / SR]).repeat(64)[:n] / 12)
        x = on - pre + np.cumsum(k) - k[0]; x = x[x < C.shape[1] - 2]; n = len(x); y = np.stack([map_coordinates(q_, [x], order=3, prefilter=False, mode="nearest") for q_ in C]); t = np.arange(n) / SR - pre / r / SR; g = np.minimum(1, (np.arange(n) + 1) / (s.atk * SR)) * np.where(t > d, np.exp(-np.maximum(0, t - d) / (s.rel * .3)), 1); z = min(n, 400); g[-z:] *= np.linspace(1, 0, z); return y * g * (v / 100) ** s.curve, int(pre / r)
class Kit:
    """piece -> {mic: folder}; layers by file name, takes in turn. hit() returns {mic: 2 x n}"""
    def __init__(s, pieces): s.p = {k: {m: s.scan(d) for m, d in v.items()} for k, v in pieces.items()}; s.rr = {}
    @staticmethod
    def scan(d):
        o = {}; [o.setdefault(int(re.search(r"vl(\d+)", f)[1]) if "vl" in os.path.basename(f) else 1, []).append(f) for f in sorted(glob.glob(d + "/*.flac") + glob.glob(d + "/*.wav"))]; assert o, d; return o
    def hit(s, piece, v, st=0.0, keep=4.0):
        o = {}; L = sorted(next(iter(s.p[piece].values()))); l = L[min(int(v / 127.01 * len(L)), len(L) - 1)]; k = s.rr.get((piece, l), -1) + 1; s.rr[(piece, l)] = k
        for m, q in s.p[piece].items(): F = q[l]; f = F[k % len(F)]; o[m] = s.raw(f, keep) * (v / 110) ** 1.1 * 2 ** (st / 24)
        return o
    @staticmethod
    def raw(f, keep):
        if f not in CACHE:
            y, sr = sf.read(f, always_2d=True); y = y[:int(keep * sr)].T; y = np.vstack([y, y]) if len(y) == 1 else y[:2]; y = resample_poly(y, SR, sr, axis=1) if sr != SR else y; e = np.abs(y).max(0); on = max(0, int(np.argmax(e > e.max() * .08)) - 30); y = y[:, on:]; y[:, -2000:] *= np.linspace(1, 0, min(2000, y.shape[1])); CACHE[f] = y / (np.abs(y).max() + 1e-9)
        return CACHE[f]
def drums():
    P = {"kick": {"cl": f"{DR}/kick_24/kick/kick", "oh": f"{DR}/kick_24/kick/oh"}}
    for k, d in (("snare", "center"), ("rim", "rimshot"), ("stick", "sidestick")): P[k] = {"cl": f"{SN}/snare_14/{d}/top", "oh": f"{SN}/snare_14/{d}/oh"}
    P["snare"]["btm"] = f"{SN}/snare_14/center/btm"
    for k, d in (("hh", "tc"), ("hhl", "cl"), ("open", "open"), ("half", "ho"), ("chik", "chik")): P[k] = {"cl": f"{DR}/hihat_14/{d}/cl", "oh": f"{DR}/hihat_14/{d}/oh"}
    for k, d in (("t1", "tom_14"), ("t2", "tom_15"), ("t3", "tom_18")): P[k] = {"cl": f"{DR}/{d}/center/cl", "oh": f"{DR}/{d}/center/oh"}
    for k, d in (("crash", "crash_17/cr"), ("crash2", "crash_sizzle_17/cr"), ("ride", "ride_22/rd"), ("bell", "ride_22/bl"), ("china", "china_18/cn")): P[k] = {"oh": f"{DR}/{d}/oh"}
    return Kit(P)
def upright(): return [(21 + 2 * int(re.search(r"_(\d+)\.wav", f)[1]), int(re.search(r"dyn(\d)", f)[1]) - 1, f) for f in sorted(glob.glob(V + "/Keys/Upright Piano/*.wav"))]
def orchestra():
    B, S, P = V + "/Brass/", V + "/Strings/", V + "/Percussion/"
    return {"tpt": Inst(find(B + "Trumpet/susvib/*.wav", 1), .07, .02, curve=.9), "tptS": Inst(find(B + "Trumpet/stac/*.wav", 1), .12, .02), "tptM": Inst(find(B + "Trumpet/harmonM-sus/*.wav", 1), .06, .02, curve=.9), "tbn": Inst(find(B + "Tenor Trombone/sus/*.wav", 1), .08, .02, curve=.9), "tbnS": Inst(find(B + "Tenor Trombone/stac/*.wav", 1), .12, .02), "tuba": Inst(find(B + "Tuba/stac/*.wav", 1), .15, .02), "horn": Inst(find(B + "F Horn/sus/*.wav", 1), .10, .03, curve=.9),
            "vln": Inst(find(S + "Violin Section/susVib/*.wav", 1), .14, .07, curve=.9), "vlnS": Inst(find(S + "Violin Section/Spic/*.wav", 1), .20, .05), "vlnP": Inst(find(S + "Violin Section/Pizz/*.wav", 1), .5, .01), "vlnT": Inst(find(S + "Violin Section/Trem/*.wav", 1), .14, .05, curve=.9), "vla": Inst(find(S + "Viola Section/susvib/*.wav", 1), .15, .06, curve=.9), "vc": Inst(find(S + "Cello Section/susvib/*.wav", 1), .16, .05, curve=.9), "vcS": Inst(find(S + "Cello Section/spic/*.wav", 1), .22, .05), "vcP": Inst(find(S + "Cello Section/pizzT/*.wav", 1), .6, .01),
            "solo": Inst(find(S + "Solo Violin/Arco Vib/*.wav", 0), .09, .05, curve=.8), "soloS": Inst(find(S + "Solo Violin/spic/*.wav", 1), .15, .04), "piano": Inst(upright(), .12), "nylon": Inst(find(NY + "/*.flac", 0), .10), "bass": Inst(find(BASS + "/sustain/*.wav", -1), .05), "bassS": Inst(find(BASS + "/staccato/*.wav", -1), .06),
            "gG": Inst(find(GTR + "/green/ord/*.wav", -1), .05), "gB": Inst(find(GTR + "/black/ord/*.wav", -1), .05), "cG": Inst(find(GTR + "/green/stac/*.wav", -1), .08), "cB": Inst(find(GTR + "/black/stac/*.wav", -1), .08), "glock": Inst(find(P + "Glock/*.wav", 1), .9, tune=False), "xylo": Inst(find(P + "Xylo/*.wav", 1), .5, tune=False)}
if __name__ == "__main__":      # what every instrument really sounds like against its label
    for k, i in orchestra().items():
        z = {}; [z.setdefault(m, f) for m, l, f in i.z if l == i.L - 1]; o = []
        for m in sorted(z)[::max(1, len(z) // 5)]:
            y, sr = sf.read(z[m], always_2d=True); y = y.mean(1); e = np.abs(y); on = int(np.argmax(e > e.max() * .2)); w = y[on + int(.08 * sr):on + int(.9 * sr)]; F = np.abs(np.fft.rfft(w * np.hanning(len(w)), 1 << 17)); n = len(F); best = max(((sum(np.interp(440 * 2 ** ((q - 69) / 12) * h * (1 << 17) / sr, np.arange(n), F) for h in range(1, 7)) - sum(np.interp(440 * 2 ** ((q - 69) / 12) * (h + .5) * (1 << 17) / sr, np.arange(n), F) for h in range(0, 6)), q) for q in np.arange(m - 13, m + 13.1, .1))); o.append(f"{m}:{best[1]:.1f}")
        print(f"{k:6s} L{i.L} {len(z):2d} pitches {min(z)}-{max(z)} | " + " ".join(o), flush=True)

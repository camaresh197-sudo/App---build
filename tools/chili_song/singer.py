"""Puts the chosen SoulX takes on the beat: tuned to the written notes, a rounder cartoon throat (WORLD), a gang behind the hook and the deep "chili dogs" answer. pick(WORK) chooses the takes: python3 singer.py WORK"""
import os, sys, glob, re, hashlib, shutil, difflib, numpy as np, soundfile as sf, pyworld as pw
from scipy.signal import butter, sosfilt, resample_poly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from soulx_meta_chili import LINES, BEAT, SM
LEAD = SM.LEAD; FORM = float(os.environ.get("FORM", "1.0")); hp = lambda x, f, o=2: sosfilt(butter(o, f, "high", fs=44100, output="sos"), x); lp = lambda x, f, o=2: sosfilt(butter(o, f, "low", fs=44100, output="sos"), x)
WHERE = [("i1", "intro", 2), ("c1", "chorus", 0), ("c2", "chorus", 2), ("c3", "chorus", 4), ("c4", "chorus", 6), ("v1", "verse", 0), ("v2", "verse", 2), ("v3", "verse", 4), ("v4", "verse", 6), ("p1", "poke", 0), ("p2", "poke", 2), ("p3", "poke", 4), ("p4", "poke", 6),
         ("b1", "ballad", 0), ("b2", "ballad", 2), ("b3", "ballad", 4), ("b4", "ballad", 6), ("b5", "awkward", 0), ("c1", "final", 0), ("c2", "final", 2), ("f3", "final", 4), ("f4", "final", 6), ("o1", "outro", 0), ("o1", "outro", 2)]
def notes(n):
    p = LEAD
    for w, x in LINES[n][1]:
        for d, m in x: yield w, p, d * BEAT, m; p += d * BEAT
def world(y, form, semi, W):
    f = f"{W}/cache/{hashlib.md5(y.tobytes() + np.asarray(semi, float).round(3).tobytes()).hexdigest()[:14]}_{form}.npy"; os.makedirs(W + "/cache", exist_ok=True)
    if not os.path.exists(f):
        y = y.astype(float); f0, t = pw.harvest(y, 44100, f0_floor=60, f0_ceil=800, frame_period=5.0); sp = pw.cheaptrick(y, f0, t, 44100); ap = pw.d4c(y, f0, t, 44100); k = sp.shape[1]; ix = np.minimum(np.arange(k) / form, k - 1); i = ix.astype(int); u = ix - i; j = np.minimum(i + 1, k - 1)
        q = lambda M: np.ascontiguousarray(M[:, i] * (1 - u) + M[:, j] * u); semi = semi if np.ndim(semi) == 0 else np.pad(semi, (0, max(0, len(f0) - len(semi))), mode="edge")[:len(f0)]; np.save(f, pw.synthesize(f0 * 2 ** (semi / 12), q(sp), q(ap), 44100, 5.0)[:len(y)].astype(np.float32))
    return np.load(f).astype(float)
def tune(n, y):      # semitones every 5 ms that bring each note home (most of the way: he is no opera singer)
    f0, t = pw.harvest(y, 44100, f0_floor=60, f0_ceil=800, frame_period=5.0); o = np.zeros(len(t))
    for w, p, d, m in notes(n):
        c = (t > p + .2 * d) & (t < p + .9 * d) & (f0 > 0)
        if w and c.sum() > 3: e = m - (69 + 12 * np.log2(np.median(f0[c]) / 440)); e = e - 12 * round(e / 12) if abs(e) > 7 else e; o[(t >= p) & (t < p + d)] = e * .85 if abs(e) < 4.5 else 0
    return np.convolve(np.pad(o, 6, "edge"), np.ones(7) / 7, "same")[6:-6]
def load(f):
    y, sr = sf.read(f); y = y if y.ndim == 1 else y.mean(1); y = resample_poly(y, 44100, sr); e = np.sqrt(np.convolve(y ** 2, np.ones(882) / 882, "same")); y = y / np.percentile(e[e > e.max() * .1], 90) * .2
    e = np.sqrt(np.maximum(lp(y ** 2, 12, 1), 1e-9)); return y * np.minimum(3.5, (.16 / np.maximum(e, .02)) ** .6)
def gate(n, y):      # silent where the score rests
    e = np.ones(len(y)); i = lambda t: int(t * 44100)
    L = list(notes(n)); [e.__setitem__(slice(i(p + .11), i(p + d - .07) if k < len(L) - 1 else None), 0) for k, (w, p, d, m) in enumerate(L) if w is None and d > .2]
    return y * np.clip(np.convolve(np.pad(e, 900, "edge"), np.ones(1801) / 1801, "same")[900:-900], 0, 1)
FIX = ("i1", "v2", "b1", "b4")
CUT = {"b1": .13}      # silent before this second of the take: he starts the "i" of "it's okay" too early ("Oh, it's okay")
def gate_new(n, y):      # silent where the score rests; opens .17 s early, his words start before the note (a late gate chops the vowel: "aren't" became "torrent")
    e = np.ones(len(y)); i = lambda t: int(t * 44100); e[:i(CUT.get(n, 0))] = 0
    L = list(notes(n)); [e.__setitem__(slice(i(p + .11), max(i(p + .11), i(p + d - .17)) if k < len(L) - 1 else None), 0) for k, (w, p, d, m) in enumerate(L) if w is None and d > .2]
    return y * np.clip(np.convolve(np.pad(e, 900, "edge"), np.ones(1801) / 1801, "same")[900:-900], 0, 1)
def lift(n, y):      # raises words he sings too softly ("it's" was heard as "ts"): vowel level per note against the line, up to +11 dB
    b = lp(hp(y, 150), 1200); L = [x for x in notes(n) if x[0]]; h = 882; V = []
    for w, p, d, m in L: q = b[max(0, int((p - .05) * 44100)):int((p + .55 * d) * 44100)]; V.append(20 * np.log10(max([q[i:i + h].std() for i in range(0, max(1, len(q) - h), h // 2)] + [1e-6])))
    g = np.zeros(len(y)); top = np.median(V)
    for (w, p, d, m), v in zip(L, V): g[max(0, int((p - .09) * 44100)):int((p + d - .06) * 44100)] = np.clip(top - 1.5 - v, 0, 11) if v > top - 30 else 0
    return y * 10 ** (np.convolve(np.pad(g, 1100, "edge"), np.ones(2201) / 2201, "same")[1100:-1100] / 20)
def place(put, T, AT, B, SR, W):
    fade = lambda z, a=.006, r=.05: z * np.minimum(1, np.arange(len(z)) / (a * SR)) * np.minimum(1, np.arange(len(z))[::-1] / (r * SR))
    for n, sec, bar in WHERE:
        y = load(f"{W}/sing/{n}.wav"); y = lift(n, y) if n in FIX else y; sh = tune(n, y); gt = gate_new if n in FIX else gate; v = fade(gt(n, world(y, FORM, sh, W))); v = np.tanh((hp(v, 130) + .8 * hp(v, 2600, 1) - .25 * lp(hp(v, 250), 600)) * 2.0) / 1.6; t = T(AT[sec] + bar) - LEAD; put("vox", v * (.78 if n == "i1" else 1), t)
        if n[0] in "cfo" or n in ("p2", "v4", "i1"):
            f = f"{W}/dbl/{n}.wav"; r = load(f) if os.path.exists(f) else y; s2 = tune(n, r)
            for form, st, pan, g, dt in ((.84, -12, -.45, 1.0, .012), (.93, .16, .7, .7, .021), (1.1, -.18, -.75, .6, .027)): put("gang", fade(gt(n, hp(world(r, form, s2 + st, W), 110))), t + dt, g, pan)
    y = load(f"{W}/sing/c1.wav")[:int((LEAD + 1.6 * BEAT) * 44100)]; low = np.tanh(2.2 * hp(world(y, .74, tune("c1", y) - 15, W), 60)); LOW = [("chorus", 4), ("chorus", 30), ("verse", 6), ("drop", 7), ("drop", 15), ("drop", 23), ("drop", 30.25), ("final", 4), ("outro", 15)]
    for s, q in LOW: put("vox", fade(low) * .55, T(AT[s], q) - LEAD)      # the deep answer
def pick(W, only=()):      # the clearest, best tuned take of every line -> sing/, the runner-up -> dbl/
    import whisper; M = whisper.load_model("small.en"); nz = lambda s: re.sub("[^a-z ]", "", s.lower().replace("'", "").replace("pokemon", "poke mon").replace("buttholes", "butt holes").replace("pokémon", "poke mon")).split(); [os.makedirs(f"{W}/{d}", exist_ok=True) for d in ("sing", "dbl")]
    for n, (tx, nt, _) in LINES.items():
        if only and n not in only: continue
        g = []
        for f in sorted(glob.glob(f"{W}/s[0-9]*/{n}.wav")):
            y, sr = sf.read(f); f0, t = pw.harvest(y.astype(float), sr, f0_floor=60, f0_ceil=800); er = [12 * np.log2(np.median(f0[k]) / 440) + 69 - m if (k := (t > p + .3 * d) & (t < p + .9 * d) & (f0 > 0)).sum() > 3 else 9. for w, p, d, m in notes(n) if w]
            h = M.transcribe(resample_poly(y, 2, 3).astype(np.float32), initial_prompt="Cha cha cha chili dogs, I love chili dogs. Pokemon, butt holes, Jeff, Patrick.", fp16=False, temperature=0.0)["text"].strip(); s = difflib.SequenceMatcher(None, nz(tx), nz(h)).ratio(); off = float((np.abs(er) > 1.5).mean()); g.append((s - .4 * off, f)); print(f"{n} {f.split('/')[-2]} words {s:.2f} off {off:.2f} | {h}", flush=True)
        g.sort(reverse=True); g and shutil.copy(g[0][1], f"{W}/sing/{n}.wav"); len(g) > 1 and shutil.copy(g[1][1], f"{W}/dbl/{n}.wav")
if __name__ == "__main__": pick(sys.argv[1], sys.argv[2].split(",") if len(sys.argv) > 2 else ())

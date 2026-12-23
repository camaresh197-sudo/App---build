"""Pick the clearest, best-tuned SoulX take of every line. Usage: python3 pick_takes.py WORK [line,line]  (WORK/s1, s2, ... -> WORK/sing, and the runner-up -> WORK/dbl, for the gang and the harmonies)"""
import sys, os, glob, re, shutil, difflib, numpy as np, soundfile as sf, whisper, pyworld as pw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from soulx_meta_title import LINES, BEAT, SM
W = sys.argv[1]; ONLY = sys.argv[2].split(",") if len(sys.argv) > 2 else list(LINES); os.makedirs(W + "/sing", exist_ok=True); os.makedirs(W + "/dbl", exist_ok=True); M = whisper.load_model("small.en"); nz = lambda s: re.sub("[^a-z ]", "", s.lower().replace("'", ""))
for n, (tx, ws) in LINES.items():
    if n not in ONLY: continue
    got = []
    for d in sorted(glob.glob(W + "/s[0-9]*/")):
        f = f"{d}{n}.wav"
        if not os.path.exists(f): continue
        y, sr = sf.read(f); f0, t = pw.harvest(y.astype(float), sr, f0_floor=60, f0_ceil=700); er = []; p = SM.LEAD
        for w, *x in ws:
            for b, m in (x[0] if w else [(x[0], 0)]):      # a word can slide over several notes
                if w: k = (t > p + .3 * b * BEAT) & (t < p + .9 * b * BEAT) & (f0 > 0); er += [12 * np.log2(np.median(f0[k]) / 440) + 69 - m] if k.sum() > 3 else [9.0]
                p += b * BEAT
        er = np.array(er); h = M.transcribe(np.interp(np.arange(0, len(y), sr / 16000), np.arange(len(y)), y).astype(np.float32), initial_prompt="I am a vaquero, a piece of shit. ", fp16=False)["text"]
        s = difflib.SequenceMatcher(None, nz(tx).split(), nz(h).split()).ratio(); off = float((np.abs(er) > 1).mean()); sc = s - off * .8
        print(f"{n} {d[-3:-1]} words {s:.2f} off-pitch {off:.2f} med {np.median(np.abs(er)):.2f}st | {h.strip()}", flush=True)
        got.append((sc, f))
    got.sort(reverse=True); shutil.copy(got[0][1], f"{W}/sing/{n}.wav"); d = f"{W}/dbl/{n}.wav"; os.path.exists(d) and os.remove(d)
    if len(got) > 1 and got[1][0] > .5: shutil.copy(got[1][1], d)

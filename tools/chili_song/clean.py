"""Radio version of the song (user, 2026-12-25): picks the best take of each clean line. Same notes and beats as the explicit one.
  1. CLEAN=1: SoulX-render targets of c3 p3 f4 b3 b4 into RENDERS/s*/ (soulx_meta_chili.target, tools/pillar_audio/soulx_run.py)
  2. CLEAN=1 python3 clean.py RENDERS W        W = a copy of the explicit song's sing/ + dbl/; the five lines are replaced
  3. CLEAN=1 python3 build_beat.py OUT W, then patch_remaster.py REMASTER OLD_MIX OUT/chili_song.wav CLEAN.wav with WIN set"""
import os, sys, glob, re, difflib, numpy as np, soundfile as sf, pyworld as pw, whisper
from scipy.signal import resample_poly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import singer as G
from soulx_meta_chili import ROOM
assert os.environ.get("CLEAN"), "run with CLEAN=1"
R, W = sys.argv[1], sys.argv[2]; M = whisper.load_model("small.en"); nz = lambda s: re.sub("[^a-z ]", "", s.lower().replace("'", "")).split()
for n in ("c3", "p3", "f4", "b3", "b4"):
    got = []
    for f in sorted(glob.glob(f"{R}/s*/{n}.wav")):
        y, sr = sf.read(f); y = y[int(.3 * sr) if n in ROOM else 0:]
        f0, t = pw.harvest(y.astype(float), sr, f0_floor=60, f0_ceil=800)
        er = [12 * np.log2(np.median(f0[k]) / 440) + 69 - m if (k := (t > p + .3 * d) & (t < p + .9 * d) & (f0 > 0)).sum() > 3 else 9. for w, p, d, m in G.notes(n) if w]
        h = M.transcribe(resample_poly(y, 16000, sr).astype(np.float32), initial_prompt="Chili dogs. Jeff, Patrick.", fp16=False, temperature=0.0)["text"].strip()
        s = difflib.SequenceMatcher(None, nz(G.LINES[n][0]), nz(h)).ratio(); off = float((np.abs(er) > 1.5).mean()); got.append((s - .4 * off, f, y, sr))
        print(f"{n} {f.split('/')[-2]} words {s:.2f} off {off:.2f} | {h}", flush=True)
    got.sort(key=lambda q: -q[0])
    for d, (_, f, y, sr) in zip(("sing", "dbl") if n == "c3" else ("sing",), got):      # only c3 had a second take behind it; f4's gang doubles the lead
        sf.write(f"{W}/{d}/{n}.wav", y, sr); print(" ", d, "=", f.split('/')[-2])

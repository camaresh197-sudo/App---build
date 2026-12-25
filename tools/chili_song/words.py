"""Finds swallowed words: how far every sung word sits under its line, in dB. Speech recognition guesses them ("it's" at -25 dB still read as "It's"), this does not. python3 words.py WORK [dir] [lead]"""
import os, sys, numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import singer as G
W, D, L = sys.argv[1], (sys.argv + ["", "sing"])[2] if len(sys.argv) > 2 else "sing", float(sys.argv[3]) if len(sys.argv) > 3 else G.LEAD
for n in G.LINES:
    f = f"{W}/{D}/{n}.wav"
    if not os.path.exists(f): continue
    y, sr = sf.read(f); y = y if y.ndim == 1 else y.mean(1); y = G.lp(G.hp(np.pad(y, (int(.1 * sr), 0)), 150 * 44100 / sr), 1200 * 44100 / sr); r = []
    for w, p, d, m in G.notes(n):
        if not w: continue
        x = y[int((p + L - G.LEAD + .1 - .05) * sr):int((p + L - G.LEAD + .1 + d * .55) * sr)]; h = int(.03 * sr); e = [x[i:i + h].std() for i in range(0, len(x) - h, h // 2)]; r.append((w, 20 * np.log10(max(e + [0.]) + 1e-6)))
    top = np.median([v for _, v in r]); bad = [f"{w} {v - top:.0f}" for w, v in r if v - top < -8]; print(n, "ok" if not bad else "QUIET: " + ", ".join(bad), flush=True)

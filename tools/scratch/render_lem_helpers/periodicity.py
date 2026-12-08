"""Scratch: roughness proxy. For loud 40 ms frames, the normalised autocorrelation
peak in the 70-600 Hz lag range (1.0 = perfectly periodic). Rattle, fry and
breathiness pull it down. Usage: python3 -I periodicity.py a.wav [b.wav ...]"""
import sys
import wave

import numpy as np

for p in sys.argv[1:]:
    w = wave.open(p)
    sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
    n, hop = int(0.04 * sr), int(0.01 * sr)
    lo, hi = int(sr / 600), int(sr / 70)
    rms = np.array([np.sqrt(np.mean(x[i:i + n] ** 2)) for i in range(0, len(x) - n, hop)])
    thr = 0.25 * rms.max()
    vals = []
    for k, i in enumerate(range(0, len(x) - n, hop)):
        if rms[k] < thr:
            continue
        f = x[i:i + n] - x[i:i + n].mean()
        ac = np.correlate(f, f, "full")[n - 1:]
        if ac[0] <= 0:
            continue
        vals.append(ac[lo:hi].max() / ac[0])
    v = np.array(vals)
    print(f"{p.split('/')[-1]:28s} loud frames {len(v):4d}  mean periodicity {v.mean():.3f}  "
          f"frames below 0.7: {np.mean(v < 0.7) * 100:5.1f}%")

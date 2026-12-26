"""The recording of the opening line drops from the note of "say" to a lower one partway through (user: it broke up the word). Re-pitches that tail back onto the held note."""
import numpy as np, pyworld as pw
def hold(y, a=3.40, b=3.55, sr=44100):
    x = y.astype(float); f0, t = pw.harvest(x, sr, f0_floor=150, f0_ceil=700, frame_period=5); sp = pw.cheaptrick(x, f0, t, sr); ap = pw.d4c(x, f0, t, sr)
    ref = f0[(t > 3.1) & (t < b) & (f0 > 0)]; note = np.median(ref); g = f0.copy(); m = (t >= b - .03) & (f0 > 0)
    g[m] = note * (1 + .012 * np.sin(2 * np.pi * 5.5 * (t[m] - b)))
    z = pw.synthesize(g, sp, ap, sr, 5)[:len(y)]; z = np.pad(z, (0, len(y) - len(z)))
    w = np.clip((np.arange(len(y)) / sr - a) / (b - .03 - a), 0, 1); return y * (1 - w) + z * w

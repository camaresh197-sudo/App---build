"""Scratch: render verse 1 under several settings and measure harshness and periodicity."""
import sys, os, wave
import numpy as np
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
import verse
R = verse.R

def metrics(path):
    w = wave.open(path); sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
    n, hop = 2048, 512
    frames = [x[i:i+n] for i in range(0, len(x)-n, hop)]
    rms = np.array([np.sqrt(np.mean(f**2)) for f in frames]); thr = 0.25 * rms.max()
    f = np.fft.rfftfreq(n, 1/sr); win = np.hanning(n)
    lo = (f >= 100) & (f < 2500); hi = (f >= 2500) & (f < 6000)
    harsh, per = [], []
    lag_lo, lag_hi = int(sr/600), int(sr/70)
    for fr, r in zip(frames, rms):
        if r < thr: continue
        s = np.abs(np.fft.rfft(fr*win))**2
        harsh.append(10*np.log10(s[hi].sum()/s[lo].sum()))
        g = fr - fr.mean(); ac = np.correlate(g[:1764], g[:1764], 'full')[1763:]
        per.append(ac[lag_lo:lag_hi].max()/ac[0])
    return np.mean(harsh), np.mean(per)

configs = []
for spk in ['Quoll', 'Civet', 'Phascogale']:
    configs.append((f'{spk}_flat_t0', spk, False, 0.0))
    configs.append((f'{spk}_expr_t0', spk, True, 0.0))
for t in [-1.5, -3.0]:
    configs.append((f'BEST_expr_t{t}', None, True, t))

results = {}
def run(name, spk, expr, toff):
    R.SPEAKER = spk; R.TENSION_OFFSET = toff
    R.VIBRATO_ST = 0.35 if expr else 0.0; R.DRIFT_ST = 0.08 if expr else 0.0
    p = f'{__import__("os").path.expanduser("~/render_lem")}/sweep/{name}.wav'
    verse.main(p, -12)
    h, per = metrics(p); results[name] = (h, per)
    print(f'{name:26s} harshness {h:6.2f} dB  periodicity {per:.3f}', flush=True)

for name, spk, expr, toff in configs[:6]:
    run(name, spk, expr, toff)
best = min(['Quoll','Civet','Phascogale'], key=lambda s: results[f'{s}_expr_t0'][0])
print('least harsh speaker with expression:', best)
for t in [-1.5, -3.0]:
    run(f'{best}_expr_t{t}', best, True, t)

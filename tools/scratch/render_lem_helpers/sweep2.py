"""Scratch: verse 1 at -24, sweep gender (formant shift) and speaker; measure tone."""
import sys, wave
import numpy as np
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
import verse
R = verse.R

def tone(path):
    w = wave.open(path); sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
    n, hop = 2048, 512
    frames = [x[i:i+n] for i in range(0, len(x)-n, hop)]
    rms = np.array([np.sqrt(np.mean(f**2)) for f in frames]); thr = 0.25 * rms.max()
    f = np.fft.rfftfreq(n, 1/sr); win = np.hanning(n)
    band = lambda s, a, b: s[(f >= a) & (f < b)].sum()
    cen, body, harsh, per = [], [], [], []
    lag_lo, lag_hi = int(sr/600), int(sr/60)
    for fr, r in zip(frames, rms):
        if r < thr: continue
        s = np.abs(np.fft.rfft(fr*win))**2
        cen.append((f*s).sum()/s.sum())
        body.append(10*np.log10(band(s,200,700)/band(s,1000,3000)))
        harsh.append(10*np.log10(band(s,2500,6000)/band(s,100,2500)))
        g = fr - fr.mean(); ac = np.correlate(g, g, 'full')[n-1:]
        per.append(ac[lag_lo:lag_hi].max()/ac[0])
    return np.mean(cen), np.mean(body), np.mean(harsh), np.mean(per)

def run(name, spk, gender):
    R.SPEAKER, R.GENDER = spk, gender
    p = f'{__import__("os").path.expanduser("~/render_lem")}/sweep/{name}.wav'
    verse.main(p, -24)
    c, b, h, pe = tone(p)
    print(f'{name:24s} centroid {c:6.0f} Hz  body {b:+6.2f} dB  harshness {h:6.2f} dB  periodicity {pe:.3f}', flush=True)
    return b

ref = tone(__import__("os").path.expanduser('~/render_lem/verse1/') + 'v3_default.wav')
print(f'{"v3_default (-12, g0)":24s} centroid {ref[0]:6.0f} Hz  body {ref[1]:+6.2f} dB  harshness {ref[2]:6.2f} dB  periodicity {ref[3]:.3f}')
for g in [0.0, -0.25, -0.5, -0.75]:
    run(f'm24_Quoll_g{g}', 'Quoll', g)
for spk in ['Civet', 'Phascogale']:
    run(f'm24_{spk}_g-0.5', spk, -0.5)

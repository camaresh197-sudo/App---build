"""How much a sung track moves: pitch motion inside voiced runs (cents per 10 ms frame, jumps over 100 cents ignored),
pitch std inside voiced runs after removing each run's mean, and loudness spread. Usage: liveliness.py name=file ..."""
import sys, numpy as np, librosa
for arg in sys.argv[1:]:
    name, f = arg.split("=")
    y, sr = librosa.load(f, sr=16000)
    f0, vf, _ = librosa.pyin(y, fmin=50, fmax=700, sr=sr, frame_length=1024, hop_length=160)
    m = 69 + 12 * np.log2(f0 / 440)
    d = np.abs(np.diff(m)) * 100; d = d[np.isfinite(d) & (d < 100)]
    runs, cur = [], []
    for x in m:
        if np.isfinite(x): cur.append(x)
        elif cur: runs.append(cur); cur = []
    if cur: runs.append(cur)
    wob = [np.std(np.array(r)[7:-7] - np.convolve(r, np.ones(15) / 15, mode="valid")) for r in runs if len(r) > 30]
    rms = librosa.feature.rms(y=y, hop_length=160)[0]; v = rms[np.isfinite(m[:len(rms)]) if len(m) >= len(rms) else slice(None)]
    v = v[v > 1e-4]
    print(f"{name:12s} pitch motion {d.mean():5.1f} c/frame | fast wobble (vibrato-ish) {np.median(wob)*100:4.1f} c | loudness p90/p10 {20*np.log10(np.percentile(v,90)/np.percentile(v,10)):4.1f} dB")

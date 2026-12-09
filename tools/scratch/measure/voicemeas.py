"""F0 median and LPC F1/F2/F3 medians over voiced, loud frames. Usage: voicemeas.py name=file.wav ..."""
import sys, numpy as np, librosa
for arg in sys.argv[1:]:
    name, f = arg.split("=")
    y, sr = librosa.load(f, sr=16000)
    f0, vf, _ = librosa.pyin(y, fmin=60, fmax=600, sr=sr, frame_length=1024, hop_length=160)
    fr = librosa.util.frame(y, frame_length=480, hop_length=160)
    F = []
    for i in range(min(fr.shape[1], len(f0))):
        if not vf[i]: continue
        x = fr[:, i] * np.hamming(480)
        if np.sqrt(np.mean(x**2)) < 0.01: continue
        x = np.append(x[0], x[1:] - 0.97 * x[:-1])
        a = librosa.lpc(x, order=12)
        r = [z for z in np.roots(a) if np.imag(z) > 0]
        fq = sorted(np.angle(r) * sr / (2 * np.pi))
        bw = [-0.5 * sr / np.pi * np.log(abs(z)) for z in r]
        fq = sorted(f for f, b in zip(np.angle(r) * sr / (2 * np.pi), bw) if 200 < f < 5000 and b < 400)
        if len(fq) >= 3: F.append(fq[:3])
    F = np.array(F)
    m = 69 + 12 * np.log2(np.nanmedian(f0[vf]) / 440)
    print(f"{name:14s} F0 median {np.nanmedian(f0[vf]):5.0f} Hz (MIDI {m:4.1f})  F1 {np.median(F[:,0]):4.0f}  F2 {np.median(F[:,1]):5.0f}  F3 {np.median(F[:,2]):5.0f} Hz")

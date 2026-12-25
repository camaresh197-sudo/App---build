"""Swaps single sung lines inside the user's own remaster (my first mix, mastered, plus their added effects) without touching anything else.
python3 patch_remaster.py REMASTER.wav OLD_MIX.wav NEW_MIX.wav OUT.wav      (all 44.1 kHz stereo, same length)
Outside the windows OUT is REMASTER bit for bit. Inside: NEW_MIX through the remaster's own EQ (learned per mid/side from REMASTER against OLD_MIX) + whatever they added below 300 Hz."""
import os, sys, numpy as np, soundfile as sf
from scipy.signal import stft, fftconvolve, butter, sosfiltfilt
WIN = {"i1": (3.55, 7.80), "v2": (27.00, 28.75), "b1": (66.55, 68.83), "b4": (78.50, 80.53)}      # seconds, set where old and new mix agree
if os.environ.get("WIN"): WIN = {k: (float(a), float(b)) for k, a, b in (w.split(":") for w in os.environ["WIN"].split(","))}      # "name:from:to,..."
r, SR = sf.read(sys.argv[1]); a, _ = sf.read(sys.argv[2]); b, _ = sf.read(sys.argv[3]); N = min(map(len, (r, a, b))); tail = r[N:]; r, a, b = r[:N], a[:N], b[:N]
ms = lambda x: np.stack([x.mean(1), (x[:, 0] - x[:, 1]) / 2]); lr = lambda m: np.stack([m[0] + m[1], m[0] - m[1]], 1); F = 4096
def learn(R, X):      # complex transfer, frames where they agree count, frames with an added effect do not
    S = lambda x: stft(x, SR, nperseg=F, noverlap=F * 3 // 4, boundary=None, padded=False)[2]; R, X = S(R), S(X); G = (R * X.conj()).sum(1) / (abs(X) ** 2).sum(1).clip(1e-12)
    for _ in range(4): e = abs(R - G[:, None] * X) / (abs(R) + 1e-7); w = 1 / (.02 + e ** 2); G = (w * R * X.conj()).sum(1) / (w * abs(X) ** 2).sum(1).clip(1e-12)
    G *= np.minimum(1, 4 / np.maximum(abs(G), 1e-9)); G[:3] = 0      # nothing real below 30 Hz to learn from: without this the quotient explodes
    h = np.fft.fftshift(np.fft.irfft(G)); return h * np.hanning(F)
RM, A, B2 = ms(r), ms(a), ms(b); out = r.copy(); db = lambda x: 20 * np.log10(np.std(x) + 1e-9)
for n, (t0, t1) in WIN.items():
    i, j = int(t0 * SR), int(t1 * SR); c0, c1 = max(0, i - 14 * SR), min(N, j + 14 * SR); P = []
    for q in (0, 1):
        h = learn(RM[q][c0:c1], A[q][c0:c1]); f = lambda x: fftconvolve(x[c0:c1], h, "same"); o, w = f(A[q]), f(B2[q]); d = np.argmax(fftconvolve(RM[q][c0:c1], o[::-1], "full")) - (len(o) - 1); o, w = np.roll(o, d), np.roll(w, d); e = RM[q][c0:c1] - o
        low = sosfiltfilt(butter(4, 300, "low", fs=SR, output="sos"), e); P.append(w + low); k = slice(i - c0, j - c0); bp = lambda x, lo, hi: sosfiltfilt(butter(3, (lo, hi), "band", fs=SR, output="sos"), x)[k]
        print(n, "mid " if q == 0 else "side", "lag", d, "| what the EQ match misses, dB under the music:", " ".join(f"{lo}-{hi}:{db(bp(e, lo, hi)) - db(bp(RM[q][c0:c1], lo, hi)):.0f}" for lo, hi in ((40, 300), (300, 1200), (1200, 4000), (4000, 12000))))
    y = lr(np.stack(P))[i - c0:j - c0]; m = int(.03 * SR); g = np.ones(j - i); g[:m] = .5 - .5 * np.cos(np.pi * np.arange(m) / m); g[-m:] = g[:m][::-1]; out[i:j] = r[i:j] * (1 - g[:, None]) + y * g[:, None]
for t0, t1 in WIN.values():      # their file is mastered up to full scale: round off what goes past .92 the same way, only in the windows
    q = out[int(t0 * SR):int(t1 * SR)]; k = np.maximum(abs(q) - .92, 0); q[k > 0] = (np.sign(q) * (.92 + .078 * np.tanh(k / .078)))[k > 0]
pk = abs(out).max(); print("peak of theirs %.3f, patched %.3f" % (abs(r).max(), pk)); sf.write(sys.argv[4], np.concatenate([out, tail]), SR, subtype="FLOAT")

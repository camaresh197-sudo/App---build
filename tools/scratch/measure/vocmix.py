"""Mix a vocal over the backing with a vocal chain, and report the vocal-over-music margin in the 1-4 kHz band while singing.
Usage: vocmix.py VOCAL.wav OUT.wav MODE   MODE: plain (as before) | clear (HPF, presence, compression, music carved under the voice) [TARGET_dB]"""
import sys, numpy as np, librosa, soundfile as sf
from scipy import signal
SR = 48000
import os
# BACKING: the song without vocals: python3 tools/gd/gd.py listen victory 90 backing.ogg --novox
b, _ = librosa.load(os.environ.get("BACKING", os.path.expanduser("~/.cache/hula-render/backing.ogg")), sr=SR, mono=False)
if b.ndim == 1: b = np.stack([b, b])
v, _ = librosa.load(sys.argv[1], sr=SR)
n = max(b.shape[1], len(v)); B = np.zeros((2, n)); B[:, :b.shape[1]] = b; V = np.zeros(n); V[:len(v)] = v
rms = lambda x: np.sqrt(np.mean(x[np.abs(x) > 1e-4] ** 2))
def band(x, lo, hi): return signal.sosfiltfilt(signal.butter(4, [lo, hi], "bandpass", fs=SR, output="sos"), x, axis=-1)
def env(x, ms=30):
    k = int(SR * ms / 1000); return np.sqrt(np.convolve(x ** 2, np.ones(k) / k, mode="same"))
def margin(Bm, Vm):
    vb, bb = band(Vm, 1000, 4000), band(Bm.mean(0), 1000, 4000)
    ev, eb = env(vb), env(bb); sung = ev > ev.max() * 10 ** (-30 / 20)
    return 20 * np.log10(np.median(ev[sung]) / np.median(eb[sung]))
g = 1.6 * rms(B[0]) / rms(V)
if sys.argv[3] == "clear":
    V = signal.sosfilt(signal.butter(2, 90, "highpass", fs=SR, output="sos"), V)           # rumble below the voice
    pres = band(V, 2000, 5000); V = V + 0.6 * pres                                          # ~+4 dB presence
    e = env(V, 10); thr = np.percentile(e[e > 1e-4], 60)                                    # 3:1 compression above thr
    gain = np.where(e > thr, (thr / np.maximum(e, 1e-9)) ** (1 - 1 / 3), 1.0); V = V * signal.savgol_filter(gain, 481, 2)
    g = 1.6 * rms(B[0]) / rms(V) * 10 ** (3 / 20)                                           # +3 dB over the old level
    ev = env(g * V, 40); duck = np.clip(ev / (ev.max() * 0.25), 0, 1)                       # music carved 1-4 kHz under the voice
    carve = 1 - (1 - 10 ** (-5 / 20)) * duck
    Bmid = band(B, 1000, 4000); B = B - Bmid + Bmid * carve
if len(sys.argv) > 4:  # TARGET dB: scale the vocal so the 1-4 kHz margin lands there (two passes; the carve depends on level)
    for _ in range(2):
        g *= 10 ** ((float(sys.argv[4]) - margin(B, g * V)) / 20)
print(f"{sys.argv[3]}: vocal over music in 1-4 kHz while singing {margin(B, g * V):+.1f} dB")
M = B + g * V; M *= 0.89 / np.abs(M).max()
sf.write(sys.argv[2], M.T, SR)

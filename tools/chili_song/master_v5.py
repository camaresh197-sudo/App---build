"""Master: tone, a gentle glue compressor, soft clip on drum peaks at 4x, look-ahead true-peak limiter. No loudness normaliser: that rides the level and pumps. python3 master_v5.py IN OUT"""
import os, sys, subprocess, re, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, sosfiltfilt, resample_poly
from scipy.ndimage import minimum_filter1d, uniform_filter1d
LUFS = float(os.environ.get("LUFS", "-9.0")); TP = float(os.environ.get("TP", "-1.0")); LEN = 119.25
def lufs(y, sr): r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-", "-af", "ebur128=peak=true", "-f", "null", "-"], input=y.T.astype("<f4").tobytes(), capture_output=True).stderr.decode()[-900:]; return [float(re.search(p, r)[1]) for p in (r"I:\s+(-?[\d.]+)", r"LRA:\s+(-?[\d.]+)", r"Peak:\s+(-?[\d.]+)")]
def shelf(x, f, db, sr, kind): return x + (10 ** (db / 20) - 1) * sosfiltfilt(butter(1, f, kind, fs=sr, output="sos"), x)
def bell(x, lo, hi, db, sr): return x + (10 ** (db / 20) - 1) * sosfiltfilt(butter(1, (lo, hi), "band", fs=sr, output="sos"), x)
def glue(y, sr, thr, ratio=2.0, a=.03, r=.18):
    h = 64; s = sosfilt(butter(2, 90, "high", fs=sr, output="sos"), y); p = np.sqrt((s[:, :s.shape[1] // h * h].reshape(2, -1, h) ** 2).mean((0, 2))); ca, cr = np.exp(-h / sr / a), np.exp(-h / sr / r); g = np.zeros(len(p)); v = p[0]
    for i, q in enumerate(p): v = q + (v - q) * (ca if q > v else cr); g[i] = v
    d = np.minimum(0, (thr - 20 * np.log10(g + 1e-7)) * (1 - 1 / ratio)); return y * 10 ** (np.interp(np.arange(y.shape[1]), np.arange(len(d)) * h, d) / 20), -d
def limit(y, sr, ceil, look=.0025, rel=.06):      # y at 4x
    pk = np.abs(y).max(0); g = np.minimum(1, ceil / np.maximum(pk, 1e-9)); L = int(look * sr); g = minimum_filter1d(g, 2 * L + 1); h = 16; q = np.minimum.reduceat(g, np.arange(0, len(g), h)); c = np.exp(-h / sr / rel); o = np.empty(len(q)); v = 1.0
    for i, z in enumerate(q): v = z if z < v else z + (v - z) * c; o[i] = v
    g = np.minimum(np.interp(np.arange(len(g)), np.arange(len(o)) * h, o), g); g = uniform_filter1d(g, L); return y * g, g
def run(src, dst):
    y, sr = sf.read(src); y = y.T; y = y[:, :int(LEN * sr)]
    if y.shape[1] < int(LEN * sr): y = np.pad(y, ((0, 0), (0, int(LEN * sr) - y.shape[1])))
    m, s = y.mean(0), (y[0] - y[1]) / 2; s = s + .25 * sosfiltfilt(butter(1, 500, "high", fs=sr, output="sos"), s); y = np.stack([m + s, m - s])
    y = bell(y, 220, 420, -1.2, sr); y = shelf(y, 9000, 2.0, sr, "high"); y = y * 10 ** ((-16 - lufs(y, sr)[0]) / 20); y, gr = glue(y, sr, -19)
    gain = LUFS + 16
    for k in range(4):
        z = resample_poly(y * 10 ** (gain / 20), 4, 1, axis=1); kn = 1.0; a = np.abs(z); z = np.where(a > .7, np.sign(z) * (.7 + (kn - .7) * np.tanh((a - .7) / (kn - .7))), z); z, g = limit(z, 4 * sr, 10 ** ((TP - .15) / 20)); w = resample_poly(z, 1, 4, axis=1); L = lufs(w, sr); tp = max(0, L[2] - TP); w *= 10 ** (-tp / 20); L = lufs(w, sr) if tp else L
        if abs(L[0] - LUFS) < .1: break
        gain += (LUFS - L[0]) * 1.1
    w *= np.r_[np.ones(w.shape[1] - 2000), np.linspace(1, 0, 2000)]; sf.write(dst, w.T, sr, subtype="PCM_24"); print("master LUFS/LRA/TP", L, "gain %.1f" % gain, "glue median %.1f max %.1f dB" % (np.median(gr), gr.max()), "limiter: over 1 dB %.1f%% of the time, max %.1f dB" % (100 * (g < .89).mean(), -20 * np.log10(g.min())))
if __name__ == "__main__": run(sys.argv[1], sys.argv[2])

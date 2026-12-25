"""My own master chain for the chili_song pipeline: width in the highs, low shelf, mud cut, presence, air, then ffmpeg loudnorm and encodes.
python3 master_mine.py IN.wav OUTDIR NAME  -> OUTDIR/NAME.{wav,mp3,ogg}"""
import os, sys, subprocess, numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt, sosfilt
SR = 44100
def hp(x, f, o=2): return sosfiltfilt(butter(o, f, "high", fs=SR, output="sos"), x, axis=0)
def lp(x, f, o=2): return sosfiltfilt(butter(o, f, "low", fs=SR, output="sos"), x, axis=0)
def bp(x, lo, hi, o=2): return sosfiltfilt(butter(o, [lo, hi], "band", fs=SR, output="sos"), x, axis=0)
src, outdir, name = sys.argv[1], sys.argv[2], sys.argv[3]
y, sr = sf.read(src, always_2d=True); assert sr == SR
m = y.mean(1); s = (y[:, 0] - y[:, 1]) * 0.5
s = s + 0.40 * hp(s, 450)                    # wider top end; lows stay mono
y = np.stack([m + s, m - s], 1)
low = y + 0.20 * lp(y, 60)                   # +1.8 dB low shelf
y = low - 0.16 * bp(y, 180, 420)             # -1.5 dB mud
y = y + 0.28 * bp(y, 2200, 4800)             # +2.2 dB presence
y = y + 0.52 * hp(y, 7500)                   # +3.8 dB air
y = y * 0.96 / np.abs(y).max()
y = np.tanh(y * 1.35) / 1.35 * 1.04          # gentle saturation for density
os.makedirs(outdir, exist_ok=True)
pre = os.path.join(outdir, f"_{name}_pre.wav"); sf.write(pre, y, SR, subtype="PCM_24")
wav = os.path.join(outdir, name + ".wav")
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", pre, "-af", "loudnorm=I=-8.5:TP=-0.6:LRA=7", "-ar", str(SR), "-c:a", "pcm_s16le", wav], check=True)
for ext, args in (("mp3", ["-c:a", "libmp3lame", "-b:a", "320k"]), ("ogg", ["-c:a", "libvorbis", "-q:a", "7"])):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", wav] + args + [os.path.join(outdir, name + "." + ext)], check=True)
os.remove(pre)
print("wrote", wav)

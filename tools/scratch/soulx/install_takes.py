"""Scratch: install chosen take clips (already 3.36 s from the 0.15 s lead, from cut_takes.py) as game vox clips:
one common gain (loudest pick at -17 dB RMS), peak <= -0.8 dBFS, 30 ms fade-out. Also writes previews/m9_lines/<clip>.ogg.
Usage: python3 install_takes.py CLIP=path.wav ..."""
import os, sys, numpy as np, librosa, soundfile as sf
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
VOX = os.path.join(ROOT, "godot", "hula", "audio", "vox"); PRE = os.path.join(ROOT, "previews", "m9_lines")
os.makedirs(PRE, exist_ok=True)
rms = lambda x: np.sqrt(np.mean(x[np.abs(x) > 1e-3] ** 2))
picks = dict(a.split("=", 1) for a in sys.argv[1:])
Y = {c: librosa.load(p, sr=44100)[0] for c, p in picks.items()}
gain = 10 ** (-17 / 20) / max(rms(y) for y in Y.values())
for c, y in Y.items():
    y = y * gain; pk = np.abs(y).max(); lim = 10 ** (-0.8 / 20)
    if pk > lim: y *= lim / pk
    f = int(0.03 * 44100); y[-f:] *= np.linspace(1, 0, f)
    sf.write(os.path.join(VOX, c + ".ogg"), y.astype(np.float32), 44100, format="OGG", subtype="VORBIS")
    sf.write(os.path.join(PRE, c + ".ogg"), y.astype(np.float32), 44100, format="OGG", subtype="VORBIS")
    print(f"{c}: {len(y)/44100:.2f} s, rms {20*np.log10(rms(y)):.1f} dB, peak {20*np.log10(np.abs(y).max()):.1f}")

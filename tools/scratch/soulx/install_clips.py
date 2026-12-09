"""Scratch: cut SoulX lines out of generated.wav into game vox clips (mono 44.1 kHz, 3.36 s from the 0.15 s lead-in,
one common gain for all lines (the loudest line's RMS at -17 dB, the game clips' typical level), peak <= -0.8 dBFS, 30 ms fade-out). Writes godot/hula/audio/vox/<clip>.ogg and
a WAV copy per line in OUT_LINES. The replaced clips stay in git history.
Usage: python3 install_clips.py RENDER_DIR OUT_LINES"""
import json, os, sys, numpy as np, librosa, soundfile as sf
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
VOX = os.path.join(ROOT, "godot", "hula", "audio", "vox")
rd, outl = sys.argv[1], sys.argv[2]; os.makedirs(outl, exist_ok=True)
y, _ = librosa.load(os.path.join(rd, "out", "generated.wav"), sr=44100)
rms = lambda x: np.sqrt(np.mean(x[np.abs(x) > 1e-3] ** 2))
segs = json.load(open(os.path.join(rd, "target.json"))); n = int(3.36 * 44100)
cut = lambda s: np.pad(y[int(s["time"][0] / 1000 * 44100):][:n], (0, max(0, n - len(y[int(s["time"][0] / 1000 * 44100):][:n]))))
gain = 10 ** (-17 / 20) / max(rms(cut(s)) for s in segs)
for s in segs:
    c = s["index"]; clip = cut(s) * gain
    old, _ = sf.read(os.path.join(VOX, c + ".ogg"))
    pk = np.abs(clip).max(); lim = 10 ** (-0.8 / 20)
    if pk > lim: clip *= lim / pk
    f = int(0.03 * 44100); clip[-f:] *= np.linspace(1, 0, f)
    sf.write(os.path.join(VOX, c + ".ogg"), clip.astype(np.float32), 44100, format="OGG", subtype="VORBIS")
    sf.write(os.path.join(outl, c + ".wav"), clip.astype(np.float32), 44100)
    print(f"{c}: rms {20*np.log10(rms(clip)):.1f} dB (was {20*np.log10(rms(old)):.1f}), peak {20*np.log10(np.abs(clip).max()):.1f}")

"""Scratch: same written melody for every voice with register off; median F0 (octave-safe) and spectral centroid."""
import json, sys
sys.path.insert(0, __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "scyllasband"))
import numpy as np
from scyllasband.runtime import ScyllasBandRuntime
B = __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "scylla", "bundle")
rt = ScyllasBandRuntime.from_bundle(B + "/onnx")
score = json.load(open(B + "/melodies/phrase_pop_00.json"))
def measure(a, sr):
    n = int(0.04 * sr); hop = int(0.01 * sr); lo, hi = int(sr / 500), int(sr / 70)
    f0s, cents = [], []
    for i in range(0, len(a) - n, hop):
        fr = a[i:i + n] - a[i:i + n].mean()
        if np.sqrt(np.mean(fr ** 2)) < 0.02: continue
        ac = np.correlate(fr, fr, "full")[n - 1:]
        if ac[0] <= 0: continue
        seg = ac[lo:hi] / ac[0]; pk = seg.max()
        k = lo + int(np.argmax(seg >= 0.9 * pk))  # lowest-lag strong peak: avoids octave-up errors
        if pk > 0.6: f0s.append(sr / k)
        spec = np.abs(np.fft.rfft(fr * np.hanning(n))); fq = np.fft.rfftfreq(n, 1 / sr)
        cents.append((spec * fq).sum() / spec.sum())
    return float(np.median(f0s)), float(np.median(cents))
for v in rt.available_voices():
    res = rt.sing(score, v, seed=0, register=False)
    a = np.asarray(res.audio, dtype=np.float32).reshape(-1)
    f, c = measure(a / (np.abs(a).max() or 1), res.sample_rate)
    print(f"{v:9s} F0 {f:6.1f} Hz  spectral centroid {c:7.0f} Hz", flush=True)

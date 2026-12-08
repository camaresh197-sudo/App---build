"""Scratch: sing one example phrase with every Scylla's Band voice; report median sung F0."""
import json, sys, time, wave
sys.path.insert(0, __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "scyllasband"))
import numpy as np
from scyllasband.runtime import ScyllasBandRuntime
B = __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "scylla", "bundle")
rt = ScyllasBandRuntime.from_bundle(B + "/onnx")
score = json.load(open(B + "/melodies/phrase_pop_00.json"))
def f0_median(a, sr):
    n = int(0.04 * sr); hop = int(0.01 * sr); lo, hi = int(sr / 600), int(sr / 60); out = []
    for i in range(0, len(a) - n, hop):
        f = a[i:i + n] - a[i:i + n].mean()
        if np.sqrt(np.mean(f ** 2)) < 0.02: continue
        ac = np.correlate(f, f, "full")[n - 1:]
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] / ac[0] > 0.6: out.append(sr / k)
    return float(np.median(out)) if out else 0.0
for v in rt.available_voices():
    t = time.time(); res = rt.sing(score, v, seed=0); a = np.asarray(res.audio, dtype=np.float32).reshape(-1)
    a = a / (np.abs(a).max() or 1)
    f = f0_median(a, res.sample_rate)
    m = 69 + 12 * np.log2(f / 440) if f else 0
    with wave.open(f"out_{v}.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(res.sample_rate); w.writeframes((a * 0.8 * 32767).astype(np.int16).tobytes())
    print(f"{v:9s} median f0 {f:6.1f} Hz (MIDI {m:5.1f})  {len(a)/res.sample_rate:.1f}s audio in {time.time()-t:.1f}s", flush=True)

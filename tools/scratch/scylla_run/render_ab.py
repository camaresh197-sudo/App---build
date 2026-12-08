import json, os, sys, wave
sys.path.insert(0, __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "scyllasband"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
from scyllasband.runtime import ScyllasBandRuntime
B = __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "scylla", "bundle")
rt = ScyllasBandRuntime.from_bundle(B + "/onnx")
score = json.load(open(B + "/melodies/phrase_pop_00.json"))
for dec in ("bigvgan", "vocos"):
    res = rt.sing(score, "ink", seed=0, decoder=dec)
    a = np.asarray(res.audio, dtype=np.float32).reshape(-1)
    a = a / (np.abs(a).max() or 1) * 0.8
    out = f"decoder_ab/{dec}.wav"
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(res.sample_rate)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
    print(out, res.sample_rate, round(len(a) / res.sample_rate, 1), "s", flush=True)

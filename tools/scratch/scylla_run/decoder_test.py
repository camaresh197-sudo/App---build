"""Scratch: Scylla's Band singing with BigVGAN (default) vs Vocos decoder. Whisper word hits and periodicity.
Phrase lyrics are never printed."""
import difflib, json, sys, time
sys.path.insert(0, __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "scyllasband"))
import os
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
import numpy as np, whisper
from scyllasband.runtime import ScyllasBandRuntime
B = __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "scylla", "bundle")
rt = ScyllasBandRuntime.from_bundle(B + "/onnx")
asr = whisper.load_model("small.en")
PHRASES = [f"phrase_pop_0{i}" for i in range(4)]
VOICES = ["ink", "rex"]
TAKES = 3
def words(t):
    import re
    return re.sub(r"[^a-z' ]+", " ", t.lower()).split()
def heard(ref, a, sr):
    x16 = np.interp(np.arange(0, len(a), sr / 16000), np.arange(len(a)), a).astype(np.float32)
    hyp = words(asr.transcribe(x16, language="en", fp16=False, temperature=0.0, condition_on_previous_text=False)["text"])
    return sum(k for _, _, k in difflib.SequenceMatcher(None, ref, hyp).get_matching_blocks()), len(ref)
def periodicity(x, sr):
    x = x.astype(np.float64); n, hop = int(0.04 * sr), int(0.01 * sr); lo, hi = int(sr / 600), int(sr / 70)
    rms = np.array([np.sqrt(np.mean(x[i:i + n] ** 2)) for i in range(0, len(x) - n, hop)])
    thr = 0.25 * rms.max(); vals = []
    for k, i in enumerate(range(0, len(x) - n, hop)):
        if rms[k] < thr: continue
        f = x[i:i + n] - x[i:i + n].mean(); ac = np.correlate(f, f, "full")[n - 1:]
        if ac[0] > 0: vals.append(ac[lo:hi].max() / ac[0])
    return float(np.mean(vals))
rows = {}
t0 = time.time()
for ph in PHRASES:
    score = json.load(open(f"{B}/melodies/{ph}.json"))
    ref = words(score["text"])
    for v in VOICES:
        for dec in ("bigvgan", "vocos"):
            for t in range(TAKES):
                res = rt.sing(score, v, seed=t, decoder=dec)
                a = np.asarray(res.audio, dtype=np.float32).reshape(-1)
                h, n = heard(ref, a, res.sample_rate)
                rows.setdefault(dec, []).append((h / n, periodicity(a, res.sample_rate)))
    print(f"{ph} done {time.time()-t0:.0f}s", flush=True)
from scipy import stats
for dec in ("bigvgan", "vocos"):
    f = np.array([r[0] for r in rows[dec]]); p = np.array([r[1] for r in rows[dec]])
    print(f"{dec:8s} words heard {f.mean():.3f} (se {stats.sem(f):.3f})  periodicity {p.mean():.3f} (se {stats.sem(p):.4f})  takes {len(f)}")
fb, pb = np.array([r[0] for r in rows["bigvgan"]]), np.array([r[1] for r in rows["bigvgan"]])
fv, pv = np.array([r[0] for r in rows["vocos"]]), np.array([r[1] for r in rows["vocos"]])
print(f"vocos minus bigvgan: words heard {fv.mean()-fb.mean():+.3f} (p={stats.ttest_ind(fv,fb,equal_write=False).pvalue if False else stats.ttest_ind(fv,fb,equal_var=False).pvalue:.3f}); "
      f"periodicity {pv.mean()-pb.mean():+.4f} (p={stats.ttest_ind(pv,pb,equal_var=False).pvalue:.3f})")

"""Scratch: time verse 1 (CHiAKi) single-process vs four parallel line processes. Same settings both ways."""
import json, multiprocessing as mp, os, sys, time
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
import verse
import render_chiaki as C
R = verse.R
C.install()
lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
vic = json.load(open(verse.D + "data_victory.json"))
cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]])
mel = [m for r in vic[1:9] for m in r[3]]
R.REST_S = 0.15
SHIFT = -12
TAKES = int(os.environ.get("TAKES", 2))
NLINES = int(os.environ.get("NLINES", 4))
JOBS = []
for clip, bar in verse.LINES[:NLINES]:
    text = verse.clean(lyr[clip])
    n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
    notes = [(m + SHIFT, d) for m, d in verse.fit(verse.notes_for(mel[bar * 16:(bar + 2) * 16]), n)]
    JOBS.append((clip, text, notes))

def one_thread():
    """Worker setup: fresh process (spawn), one thread for ONNX Runtime and PyTorch, so 4 workers fit 4 cores."""
    import onnxruntime as ort, torch
    n = max(1, (os.cpu_count() or 4) // len(JOBS))  # share the cores evenly between workers
    torch.set_num_threads(n)
    def session(path):
        if path not in R._SESSIONS:
            o = ort.SessionOptions(); o.intra_op_num_threads = n; o.inter_op_num_threads = 1
            R._SESSIONS[path] = ort.InferenceSession(path, sess_options=o, providers=["CPUExecutionProvider"])
        return R._SESSIONS[path]
    R.session = session

def work(job):
    clip, text, notes = job
    t0 = time.time()
    # every take, no early stop, so both runs do identical work
    best = None
    for k in range(TAKES):
        pcm = R.render(R.cache_dir(), text, notes, k, cmu)[0]
        errs, nw = R.word_errors(text, pcm)
        best = errs if best is None else min(best, errs)
    return clip, time.time() - t0, best

if __name__ == "__main__":
    t = time.time()
    single = [work(j) for j in JOBS]
    t_single = time.time() - t
    print("single process (4 threads), lines in order:", " ".join(f"{c}:{s:.0f}s" for c, s, _ in single), f"total {t_single:.0f}s", flush=True)
    t = time.time()
    with mp.get_context("spawn").Pool(len(JOBS), initializer=one_thread) as pool:
        par = pool.map(work, JOBS, chunksize=1)
    t_par = time.time() - t
    print(f"{len(JOBS)} spawned processes ({max(1, (os.cpu_count() or 4) // len(JOBS))} threads each), in parallel:", " ".join(f"{c}:{s:.0f}s" for c, s, _ in par), f"total {t_par:.0f}s (incl. model loading)", flush=True)
    print(f"speedup {t_single / t_par:.2f}x")

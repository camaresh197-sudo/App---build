"""Scratch: best-of-N (N=3,4,6) for CHiAKi verse 1 at two step settings.
Renders 16 takes per line per setting, scores each take (Whisper + name hint + sound-alike),
then bootstraps best-of-N picks from the 16 takes. Lyric text is never printed."""
import json, os, re, sys, time, difflib
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
import verse
import render_chiaki as C
R = verse.R
C.install()
TAKES, LINES_N = 16, 4
lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
vic = json.load(open(verse.D + "data_victory.json"))
cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]])
mel = [m for r in vic[1:9] for m in r[3]]
R.REST_S = 0.15
SHIFT = -12
names = sorted({w for c, _ in verse.LINES for i, w in enumerate(re.sub(r"[^A-Za-z' ]+", " ", lyr[c]).split()) if i > 0 and w[0].isupper()})
HINT = " ".join(names)
asr = R._asr()
SAME = {"because": "cuz", "cause": "cuz", "coz": "cuz"}
def sound(w):
    pr = cmu.get(w) or cmu.get(w.strip("'"))
    return tuple(p.rstrip("012") for p in pr[0]) if pr else None
def heard(text, pcm):
    x = pcm.astype(np.float32) / 32768
    x16 = np.interp(np.arange(0, len(x), R.SR / 16000), np.arange(len(x)), x).astype(np.float32)
    ws = R.clean_words(text)
    hyp = [SAME.get(h, h) for h in R.clean_words(asr.transcribe(x16, language="en", fp16=False, temperature=0.0,
           condition_on_previous_text=False, initial_prompt=HINT)["text"])]
    hyp = [next((r for r in ws if r != h and sound(r) and sound(r) == sound(h)), h) for h in hyp]
    ok = sum(k for a, b, k in difflib.SequenceMatcher(None, ws, hyp).get_matching_blocks())
    return ok, len(ws)
SETTINGS = [("current 40/20", 40, 20), ("halved 20/10", 20, 10)]
LINES_DATA = []
for clip, bar in verse.LINES[:LINES_N]:
    text = verse.clean(lyr[clip])
    n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
    LINES_DATA.append((clip, text, [(m + SHIFT, d) for m, d in verse.fit(verse.notes_for(mel[bar*16:(bar+2)*16]), n)]))
OUT = {}
for name, vs, acs in SETTINGS:
    C.VARIANCE_STEPS, C.ACOUSTIC_STEPS, C.PITCH_STEPS = vs, acs, 10
    t0 = time.time(); H = np.zeros((LINES_N, TAKES)); W = np.zeros(LINES_N)
    for li, (clip, text, notes) in enumerate(LINES_DATA):
        for t in range(TAKES):
            pcm = C.render(None, text, notes, t, cmu)[0]
            H[li, t], nw = heard(text, pcm); W[li] = nw
    OUT[name] = (H, W)
    np.savez(f"bestof_{vs}_{acs}.npz", H=H, W=W)
    print(f"{name}: rendered {LINES_N}x{TAKES} takes in {time.time()-t0:.0f}s", flush=True)
rng = np.random.default_rng(0)
B = 4000
print("\nbest-of-N, words heard (mean over lines, bootstrap over which takes are drawn):")
res = {}
for name, *_ in SETTINGS:
    H, W = OUT[name]
    for N in (3, 4, 6):
        vals = np.empty(B)
        for b in range(B):
            pick = np.array([rng.choice(TAKES, N, replace=False) for _ in range(LINES_N)])
            best = np.array([H[li, pick[li]].max() / W[li] for li in range(LINES_N)])
            vals[b] = best.mean()
        res[(name, N)] = vals
        print(f"  {name:14s} best-of-{N}: {vals.mean():.3f}  (95% {np.percentile(vals,2.5):.3f}-{np.percentile(vals,97.5):.3f})", flush=True)
print("\ndifferences (mean, 95% interval; interval excluding 0 means a real difference):")
pairs = [(("current 40/20", 3), ("halved 20/10", 3)), (("current 40/20", 4), ("halved 20/10", 4)),
         (("current 40/20", 6), ("halved 20/10", 6)), (("halved 20/10", 3), ("halved 20/10", 6)),
         (("halved 20/10", 4), ("halved 20/10", 6)), (("halved 20/10", 3), ("halved 20/10", 4)),
         (("current 40/20", 3), ("current 40/20", 6))]
for a, b in pairs:
    d = res[a] - res[b]
    print(f"  {a[0]} best-of-{a[1]}  minus  {b[0]} best-of-{b[1]}: {d.mean():+.3f} "
          f"(95% {np.percentile(d,2.5):+.3f} to {np.percentile(d,97.5):+.3f})", flush=True)

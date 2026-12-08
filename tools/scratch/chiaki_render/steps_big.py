"""Scratch: CHiAKi verse 1, every take scored (no best-of), 16 takes x 4 lines per setting.
Per-take word-hit fraction and periodicity, with mean, standard error and a Welch t-test vs the current settings.
Lyric text is never printed."""
import json, os, re, sys, time, difflib
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
from scipy import stats
import verse
import render_chiaki as C
R = verse.R
C.install()
TAKES = 16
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
    ok = 0
    for a, b, k in difflib.SequenceMatcher(None, ws, hyp).get_matching_blocks(): ok += k
    return ok, len(ws)
def periodicity(x, sr):
    x = x.astype(np.float64); n, hop = int(0.04 * sr), int(0.01 * sr)
    lo, hi = int(sr / 600), int(sr / 70)
    rms = np.array([np.sqrt(np.mean(x[i:i + n] ** 2)) for i in range(0, len(x) - n, hop)])
    thr = 0.25 * rms.max(); vals = []
    for k, i in enumerate(range(0, len(x) - n, hop)):
        if rms[k] < thr: continue
        f = x[i:i + n] - x[i:i + n].mean(); ac = np.correlate(f, f, "full")[n - 1:]
        if ac[0] > 0: vals.append(ac[lo:hi].max() / ac[0])
    return float(np.mean(vals))
SETTINGS = [("current 40/20/10", 40, 20, 10), ("variance+acoustic 20/10, pitch 10", 20, 10, 10), ("all halved 20/10/5", 20, 10, 5)]
LINES_DATA = []
for clip, bar in verse.LINES:
    text = verse.clean(lyr[clip])
    n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
    LINES_DATA.append((clip, text, [(m + SHIFT, d) for m, d in verse.fit(verse.notes_for(mel[bar*16:(bar+2)*16]), n)]))
RES = {}
for name, vs, acs, ps in SETTINGS:
    C.VARIANCE_STEPS, C.ACOUSTIC_STEPS, C.PITCH_STEPS = vs, acs, ps
    t0 = time.time(); frac = []; per = []
    for clip, text, notes in LINES_DATA:
        for t in range(TAKES):
            pcm = C.render(None, text, notes, t, cmu)[0]
            ok, nw = heard(text, pcm)
            frac.append(ok / nw); per.append(periodicity(pcm, R.SR))
    RES[name] = (np.array(frac), np.array(per))
    print(f"{name:34s} takes {len(frac)}  words heard per take {np.mean(frac):.3f} (se {stats.sem(frac):.3f})  "
          f"periodicity {np.mean(per):.3f} (se {stats.sem(per):.4f})  time {time.time()-t0:.0f}s", flush=True)
base_f, base_p = RES[SETTINGS[0][0]]
for name, *_ in SETTINGS[1:]:
    f, p = RES[name]
    tf = stats.ttest_ind(f, base_f, equal_var=False); tp = stats.ttest_ind(p, base_p, equal_var=False)
    print(f"vs current: {name:34s} words heard diff {f.mean()-base_f.mean():+.3f} (p={tf.pvalue:.3f});  "
          f"periodicity diff {p.mean()-base_p.mean():+.4f} (p={tp.pvalue:.3f})", flush=True)

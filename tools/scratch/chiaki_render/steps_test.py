"""Scratch: CHiAKi verse 1 at two diffusion-step settings. Whisper word hits (hint + sound-alike) and periodicity.
Lyric text is never printed."""
import json, os, re, sys, time
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
import verse
import render_chiaki as C
R = verse.R
C.install()
TAKES = 4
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
def hits(text, pcm):
    x = pcm.astype(np.float32) / 32768
    x16 = np.interp(np.arange(0, len(x), R.SR / 16000), np.arange(len(x)), x).astype(np.float32)
    ws = R.clean_words(text); cnt = [0] * len(ws)
    hyp = [SAME.get(h, h) for h in R.clean_words(asr.transcribe(x16, language="en", fp16=False, temperature=0.0,
           condition_on_previous_text=False, initial_prompt=HINT)["text"])]
    hyp = [next((r for r in ws if r != h and sound(r) and sound(r) == sound(h)), h) for h in hyp]
    import difflib
    for a, b, k in difflib.SequenceMatcher(None, ws, hyp).get_matching_blocks():
        for i in range(a, a + k): cnt[i] += 1
    return cnt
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
SETTINGS = {"40/20 steps (current)": (40, 20), "20/10 steps": (20, 10)}
for name, (vs, acs) in SETTINGS.items():
    C.VARIANCE_STEPS, C.ACOUSTIC_STEPS, C.PITCH_STEPS = vs, acs, max(5, acs // 2)
    t0 = time.time(); tot_hit = tot_w = 0; per = []; pers = []
    for clip, bar in verse.LINES:
        text = verse.clean(lyr[clip])
        n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
        notes = [(m + SHIFT, d) for m, d in verse.fit(verse.notes_for(mel[bar*16:(bar+2)*16]), n)]
        best = None
        for t in range(TAKES):
            pcm = C.render(None, text, notes, t, cmu)[0]
            cnt = hits(text, pcm)
            per_take = sum(c > 0 for c in cnt)
            pers.append(periodicity(pcm, R.SR))
            if best is None or per_take > best[0]: best = (per_take, cnt)
        tot_hit += best[0]; tot_w += len(cnt)
        per.append(f"{clip} {best[0]}/{len(cnt)}")
    print(f"{name:24s} best-of-{TAKES} words heard {tot_hit}/{tot_w} ({', '.join(per)})  "
          f"mean periodicity over all takes {np.mean(pers):.3f}  time {time.time()-t0:.0f}s", flush=True)

"""Scratch: per-word-position hits for a voice. Usage: posv.py VOICE TAKES [SHIFT] (voice: lem|chiaki|hanami[:Speaker])"""
import difflib, json, os, re, sys
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
import verse
R = verse.R
voice, takes = sys.argv[1], int(sys.argv[2])
shift = int(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else None
if voice.startswith("chiaki"):
    import render_chiaki as M; M.install(); render = lambda *a: M.render(*a)
elif voice.startswith("hanami"):
    import render_hanami as M; M.install(); render = lambda *a: M.render(*a)
    if ":" in voice: M.SPEAKER = voice.split(":")[1]
else:
    render = R.render
vic = json.load(open(verse.D + "data_victory.json"))
lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]])
mel = [m for r in vic[1:9] for m in r[3]]
R.REST_S = 0.15
if shift is None: shift = R.best_octave(mel)
asr = R._asr()
names = sorted({w for c, _ in verse.LINES for i, w in enumerate(re.sub(r"[^A-Za-z' ]+", " ", lyr[c]).split()) if i > 0 and w[0].isupper()})
HINT = " ".join(names) if "--hint" in sys.argv else None
def sound(w):
    pr = cmu.get(w) or cmu.get(w.strip("'"))
    return tuple(p.rstrip("012") for p in pr[0]) if pr else None
tot = hit = 0; rows = []
for clip, bar in verse.LINES:
    text = verse.clean(lyr[clip])
    n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
    notes = [(m + shift, d) for m, d in verse.fit(verse.notes_for(mel[bar*16:(bar+2)*16]), n)]
    ws = R.clean_words(text); cnt = [0] * len(ws)
    for t in range(takes):
        pcm = render(R.cache_dir(), text, notes, t, cmu)[0]
        x = pcm.astype(np.float32) / 32768
        x16 = np.interp(np.arange(0, len(x), R.SR / 16000), np.arange(len(x)), x).astype(np.float32)
        hyp = R.clean_words(asr.transcribe(x16, language="en", fp16=False, temperature=0.0, condition_on_previous_text=False, initial_prompt=HINT)["text"])
        hyp = [{"because": "cuz", "cause": "cuz", "coz": "cuz"}.get(h, h) for h in hyp]
        if "--sound" in sys.argv:  # a differently spelled word that sounds the same counts
            hyp = [next((r for r in ws if r != h and sound(r) and sound(r) == sound(h)), h) for h in hyp]
        for a, b, k in difflib.SequenceMatcher(None, ws, hyp).get_matching_blocks():
            for i in range(a, a + k): cnt[i] += 1
    rows.append(clip + " " + "".join(map(str, cnt))); hit += sum(cnt); tot += len(ws) * takes
print(f"{voice + (' hint' if HINT else ''):22s} shift {shift:+d} hit {hit/tot:6.1%}  {'  '.join(rows)}", flush=True)

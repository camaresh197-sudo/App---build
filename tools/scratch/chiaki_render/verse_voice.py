"""Scratch: verse 1, best of 6 takes scored by Whisper with the lyric's names as a spelling hint.
Usage: python3 -I verse_voice.py VOICE OUT.wav   (VOICE: lem | chiaki | hanami[:Root|Fragrance|Nectar])"""
import json, os, re, sys
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
import verse
R = verse.R
voice, out = sys.argv[1], sys.argv[2]
if voice.startswith("chiaki"):
    import render_chiaki as M; M.install()
elif voice.startswith("hanami"):
    import render_hanami as M; M.install()
    if ":" in voice: M.SPEAKER = voice.split(":")[1]
lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
names = sorted({w for c, _ in verse.LINES for i, w in enumerate(re.sub(r"[^A-Za-z' ]+", " ", lyr[c]).split()) if i > 0 and w[0].isupper()})
HINT = " ".join(names)
cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]])
SAME = {"because": "cuz", "cause": "cuz", "coz": "cuz"}
def sound(w):
    pr = cmu.get(w) or cmu.get(w.strip("'"))
    return tuple(p.rstrip("012") for p in pr[0]) if pr else None
def word_errors(text, pcm):
    asr = R._asr()
    x = pcm.astype(np.float32) / 32768
    x16 = np.interp(np.arange(0, len(x), R.SR / 16000), np.arange(len(x)), x).astype(np.float32)
    ref = R.clean_words(text)
    hyp = [SAME.get(h, h) for h in R.clean_words(asr.transcribe(x16, language="en", fp16=False, temperature=0.0,
           condition_on_previous_text=False, initial_prompt=HINT)["text"])]
    hyp = [next((r for r in ref if r != h and sound(r) and sound(r) == sound(h)), h) for h in hyp]
    d = np.zeros((len(ref) + 1, len(hyp) + 1), dtype=int); d[:, 0] = range(len(ref) + 1); d[0, :] = range(len(hyp) + 1)
    for i in range(1, len(ref) + 1):
        for j in range(1, len(hyp) + 1):
            d[i, j] = min(d[i-1, j] + 1, d[i, j-1] + 1, d[i-1, j-1] + (ref[i-1] != hyp[j-1]))
    return int(d[-1, -1]), len(ref)
R.word_errors = word_errors
if os.environ.get("BEST_OF"): R.BEST_OF = int(os.environ["BEST_OF"])
verse.main(out, "auto")

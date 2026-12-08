"""Scratch: WER of CHiAKi verse-1 lines under named settings (texts never printed)."""
import json, os, sys
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
import render_chiaki as C
import verse
R = verse.R
C.install()
TAKES = int(sys.argv[1]) if len(sys.argv) > 1 else 3
vic = json.load(open(verse.D + "data_victory.json"))
lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]])
mel = [m for r in vic[1:9] for m in r[3]]
R.REST_S = 0.15
def lines(shift):
    out = []
    for clip, bar in verse.LINES:
        text = verse.clean(lyr[clip])
        n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
        out.append((clip, text, [(m + shift, d) for m, d in verse.fit(verse.notes_for(mel[bar*16:(bar+2)*16]), n)]))
    return out
def score(name, settings, shift=-12):
    for k, v in settings.items():
        setattr(C, k, v)
    e = n = 0; per = []
    for clip, text, notes in lines(shift):
        el = 0
        for t in range(TAKES):
            pcm, _, _ = C.render(None, text, notes, t, cmu)
            err, nw = R.word_errors(text, pcm); el += err; n += nw
        e += el; per.append(f"{clip} {el}/{nw*TAKES}")
    print(f"{name:30s} WER {e/n:6.1%}  ({', '.join(per)})", flush=True)
base = dict(PITCH_MODEL=True, EXPR=1.0, GENDER=0.0, TENSION_OFFSET=0.0, BREATH_OFFSET=0.0, VELOCITY=1.0)
for name, extra, sh in [("pitch model", {}, -12), ("hand pitch", {"PITCH_MODEL": False}, -12),
                        ("pitch model, -24", {}, -24), ("pitch model, velocity 1.3", {"VELOCITY": 1.3}, -12),
                        ("pitch model, expr 0.5", {"EXPR": 0.5}, -12)]:
    score(name, {**base, **extra}, sh)

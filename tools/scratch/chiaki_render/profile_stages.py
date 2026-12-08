"""Scratch: where the time goes in one CHiAKi line render + Whisper scoring (one process, warm and cold)."""
import json, os, sys, time
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
import verse
import render_chiaki as C
R = verse.R
T = {}
_run = R.run
def timed_run(sess, feeds):
    name = next(k for k, v in R._SESSIONS.items() if v is sess).split("/")[-1]
    t = time.time(); out = _run(sess, feeds); T[name] = T.get(name, 0) + time.time() - t
    return out
R.run = timed_run
_sess = R.session
def timed_session(path):
    t = time.time(); s = _sess(path); T["load:" + path.split("/")[-1]] = T.get("load:" + path.split("/")[-1], 0) + time.time() - t
    return s
R.session = timed_session
t = time.time(); cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]]); T["load:cmudict"] = time.time() - t
lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
vic = json.load(open(verse.D + "data_victory.json"))
mel = [m for r in vic[1:9] for m in r[3]]
R.REST_S = 0.15
text = verse.clean(lyr["A0"])
n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
notes = [(m - 12, d) for m, d in verse.fit(verse.notes_for(mel[0:32]), n)]
for rnd in ("cold", "warm", "warm2"):
    T.clear()
    t = time.time(); pcm = C.render(None, text, notes, 0, cmu)[0]; total = time.time() - t
    t = time.time(); asr = R._asr(); T["load:whisper"] = time.time() - t
    t = time.time(); R.word_errors(text, pcm); T["whisper transcribe"] = time.time() - t
    print(f"--- {rnd}: render {total:.1f}s for {len(pcm)/R.SR:.1f}s audio")
    for k, v in sorted(T.items(), key=lambda kv: -kv[1]):
        if v > 0.05: print(f"   {k:40s} {v:6.2f}s")

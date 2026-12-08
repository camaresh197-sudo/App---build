"""Scratch: verse 1 with a Scylla's Band voice (Python engine, ONNX bundle).
Usage: python3 -I sing_verse.py VOICE OUT.wav [TAKES]   Lyric text never printed."""
import json, os, re, sys, wave
sys.path.insert(0, __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "scyllasband"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
import verse
from scyllasband.runtime import ScyllasBandRuntime
R = verse.R
BUNDLE = __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "scylla", "bundle", "onnx")
QUARTER = 4 * verse.VE  # seconds per beat
NAMES = "C C# D D# E F F# G G# A A# B".split()

def pitch(m):
    return f"{NAMES[m % 12]}{m // 12 - 1}"

def line_score(text, notes, gap=0.3):
    words = R.clean_words(text)
    assert len(words) == len(notes), "one syllable per word expected"
    ns = [[w, pitch(int(m)), d / QUARTER] for w, (m, d) in zip(words, notes)]
    ns[-1][2] -= gap / QUARTER
    return ns + [["-", "rest", gap / QUARTER]]

def main(voice, out, takes=1):
    vic = json.load(open(verse.D + "data_victory.json"))
    lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
    cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]])
    mel = [m for r in vic[1:9] for m in r[3]]
    rt = ScyllasBandRuntime.from_bundle(BUNDLE)
    sr = None; mix = None
    for clip, bar in verse.LINES:
        text = verse.clean(lyr[clip])
        n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
        notes = verse.fit(verse.notes_for(mel[bar * 16:(bar + 2) * 16]), n)
        score = {"text": " ".join(R.clean_words(text)), "bpm": 60 / QUARTER, "style": "pop",
                 "notes": [["-", "rest", 0.15 / QUARTER]] + line_score(text, notes)}
        best = None
        for t in range(takes):
            res = rt.sing(score, voice, seed=t)
            a = np.asarray(res.audio, dtype=np.float32).reshape(-1)
            errs = None
            if takes > 1 and hasattr(R, "word_errors_hint"):
                errs = R.word_errors_hint(text, a, res.sample_rate)
            if best is None or (errs is not None and errs < best[1]):
                best = (a, errs)
            if errs == 0:
                break
        a = best[0]; sr = res.sample_rate
        if mix is None:
            mix = np.zeros(int((8 * 16 * verse.VE + 1.0) * sr), dtype=np.float32)
        s = int(bar * 16 * verse.VE * sr)
        mix[s:s + len(a)] += a[:len(mix) - s]
        print(clip, "done", "" if best[1] is None else f"misheard {best[1]}", flush=True)
    pcm = (mix / float(np.abs(mix).max()) * 0.8 * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
    print(out, sr)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)

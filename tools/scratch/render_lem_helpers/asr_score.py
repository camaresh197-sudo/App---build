"""Scratch: intelligibility score for verse 1 renders.

Renders each verse line with tools/render_lem.py under a named setting, transcribes it with
Whisper, and prints the word error rate (WER) against the project's lyric file. The lyric text
and transcripts are never printed. Usage: python3 -I asr_score.py [takes]
"""
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import verse  # noqa: E402
import whisper  # noqa: E402

R = verse.R
D = verse.D
TAKES = int(sys.argv[1]) if len(sys.argv) > 1 else 3
SAME = {"because": "cuz", "cause": "cuz", "'cause": "cuz", "coz": "cuz"}


def words(t):
    return [SAME.get(w, w) for w in re.sub(r"[^a-z' ]+", " ", t.lower()).split()]


def wer(ref, hyp):
    d = np.zeros((len(ref) + 1, len(hyp) + 1), dtype=int)
    d[:, 0] = range(len(ref) + 1)
    d[0, :] = range(len(hyp) + 1)
    for i in range(1, len(ref) + 1):
        for j in range(1, len(hyp) + 1):
            d[i, j] = min(d[i - 1, j] + 1, d[i, j - 1] + 1, d[i - 1, j - 1] + (ref[i - 1] != hyp[j - 1]))
    return d[-1, -1], len(ref)


def score(name, settings, model, lines):
    for k, v in settings.items():
        setattr(R, k, v)
    errs = tot = 0
    per_line = []
    for clip, text, notes in lines:
        e_line = n_line = 0
        for t in range(TAKES):
            pcm, _, _ = R.render(R.cache_dir(), text, notes, t, CMU)
            x = pcm.astype(np.float32) / 32768
            x16 = np.interp(np.arange(0, len(x), R.SR / 16000), np.arange(len(x)), x).astype(np.float32)
            hyp = model.transcribe(x16, language="en", fp16=False, temperature=0.0,
                                   condition_on_previous_text=False)["text"]
            e, n = wer(words(text), words(hyp))
            e_line += e
            n_line += n
        per_line.append(f"{clip} {e_line / n_line:.0%}")
        errs += e_line
        tot += n_line
    print(f"{name:34s} WER {errs / tot:6.1%}  ({', '.join(per_line)})", flush=True)


if __name__ == "__main__":
    vic = json.load(open(D + "data_victory.json"))
    lyr = json.load(open(D + "data_lyrics.json"))["victory_vocals"]
    CMU = R.cmu_dict()
    CMU.setdefault("cuz", [["K", "AH0", "Z"]])
    mel = [m for r in vic[1:9] for m in r[3]]
    R.REST_S = 0.15

    def lines_at(shift):
        out = []
        for clip, bar in verse.LINES:
            text = verse.clean(lyr[clip])
            n = sum(R.is_vowel(p) for p in R.line_to_phones(text, CMU))
            notes = [(m + shift, d) for m, d in verse.fit(verse.notes_for(mel[bar * 16:(bar + 2) * 16]), n)]
            out.append((clip, text, notes))
        return out

    model = whisper.load_model("small.en")
    base = dict(SPEAKER="Quoll", GENDER=-0.5, TENSION_OFFSET=-1.5, VIBRATO_ST=0.35, DRIFT_ST=0.08,
                FULL_VOWEL_S=0.0, VELOCITY=1.0)
    low = lines_at(-24)
    for name, extra in [("baseline", {}), ("full vowels on notes >=0.3s", {"FULL_VOWEL_S": 0.3}),
                        ("velocity 1.3", {"VELOCITY": 1.3}),
                        ("full vowels + velocity 1.3", {"FULL_VOWEL_S": 0.3, "VELOCITY": 1.3})]:
        score(name, {**base, **extra}, model, low)

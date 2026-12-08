"""Scratch: render verse 1 (v-A, clips A0/A2/A4/A6) with tools/render_lem.py.

Usage: python3 -I verse.py OUT.wav SHIFT_SEMITONES
Lyric text is read from the project file and never printed.
"""
import json
import os
import re
import sys
import wave

import numpy as np

sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import cmudict  # noqa: E402
import render_lem as R  # noqa: E402

D = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "..", "..", "godot", "hula", "data", "")
VE = 0.105  # seconds per victory step, 16 steps per bar
LINES = [("A0", 0), ("A2", 2), ("A4", 4), ("A6", 6)]


def clean(t):
    return re.sub(r"[^A-Za-z' ]+", " ", t).strip()


def notes_for(span):
    onsets = [(i, m) for i, m in enumerate(span) if m > 0]
    return [[m, ((onsets[k + 1][0] if k + 1 < len(onsets) else len(span)) - i) * VE]
            for k, (i, m) in enumerate(onsets)]


def fit(notes, n):
    notes = [list(x) for x in notes]
    while len(notes) < n:
        k = max(range(len(notes)), key=lambda i: notes[i][1])
        d = notes[k][1] / 2
        notes[k][1] = d
        notes.insert(k + 1, [notes[k][0], d])
    while len(notes) > n:
        k = min(range(len(notes) - 1), key=lambda i: notes[i][1] + notes[i + 1][1])
        notes[k] = [notes[k][0], notes[k][1] + notes[k + 1][1]]
        del notes[k + 1]
    return notes


def main(out, shift):
    vic = json.load(open(D + "data_victory.json"))
    lyr = json.load(open(D + "data_lyrics.json"))["victory_vocals"]
    cmu = cmudict.dict()
    cmu.setdefault("cuz", [["K", "AH0", "Z"]])
    mel = [m for r in vic[1:9] for m in r[3]]
    if shift == "auto":
        shift = R.best_octave(mel)  # one octave choice for the whole verse
        print("verse octave shift", shift)
    shift = int(shift)
    R.REST_S = 0.15
    sr = R.SR
    lead = R.REST_S  # each line starts one lead-in early so its first vowel is on the beat
    mix = np.zeros(int((8 * 16 * VE + lead) * sr) + sr, dtype=np.float32)
    for clip, bar in LINES:
        text = clean(lyr[clip])
        n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
        notes = [(m + shift, d) for m, d in fit(notes_for(mel[bar * 16:(bar + 2) * 16]), n)]
        pcm, _, _, errs, nw = R.render_best(R.cache_dir(), text, notes, cmu=cmu)
        print(clip, "recognised", "not scored" if errs is None else f"{nw - errs}/{nw} words")
        x = pcm.astype(np.float32) / 32767
        s = int(bar * 16 * VE * sr)  # bar start, shifted by the lead-in padding at the front
        mix[s:s + len(x)] += x[:len(mix) - s]
    pcm = (mix / float(np.abs(mix).max()) * 0.8 * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    print(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "auto")

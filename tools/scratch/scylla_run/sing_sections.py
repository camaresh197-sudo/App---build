"""Scratch: verse 1, chorus 1 (E lines) and verse 2 with a Scylla's Band voice, on the song's own bar grid
(v-A, v-hold, v-B, v-hold, v-C = rows 1-26 of data_victory.json). Vocals only, no backing.
Lines sit on the game's clock (sound.gd: music starts 0.08 s in, hold rows play 8 steps, a clip starts its 0.15 s
lead-in early), so the output lines up with `gd.py listen victory 46 OUT --novox` from 0 s.
Usage: python3 -I sing_sections.py VOICE OUT.wav [TAKES] [SHIFT] [GLIDE_S]   Lyric text never printed."""
import json, os, sys, wave
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "."))
import sing_verse as S  # sets up paths, runtime import and the Lem helpers
import numpy as np
import glide

verse, R = S.verse, S.R
# (clip, first row in data_victory.json); each line spans two bars, as in sound.gd _vox_key
LINES = [("A0", 1), ("A2", 3), ("A4", 5), ("A6", 7),
         ("E0", 10), ("E1", 12), ("E2", 14), ("E3", 16),
         ("C0", 19), ("C2", 21), ("C4", 23), ("C6", 25)]
LAST_ROW = 26
START, LEAD = 0.08, 0.15


def row_time(vic, row):
    return START + sum(8 if int(vic[i][17]) == 1 else 16 for i in range(row)) * verse.VE


def score_notes(words, cmu, notes, gap=0.3):
    """One note per syllable; a word of k syllables becomes word~1..word~k."""
    out, i = [], 0
    for w in words:
        k = max(1, sum(R.is_vowel(p) for p in R.line_to_phones(w, cmu)))
        for j in range(k):
            m, d = notes[i]; i += 1
            out.append([w if k == 1 else f"{w}~{j + 1}", S.pitch(int(m)), d / S.QUARTER])
    assert i == len(notes)
    out[-1][2] -= gap / S.QUARTER
    return out + [["-", "rest", gap / S.QUARTER]]


def main(voice, out, takes=3, shift=-24, glide_s=0.0):
    glide.install(glide_s)
    vic = json.load(open(verse.D + "data_victory.json"))
    lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
    cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]]); cmu.setdefault("hes", [["HH", "IY1", "Z"]])
    rt = S.ScyllasBandRuntime.from_bundle(S.BUNDLE)
    bar_s = 16 * verse.VE
    mix, sr = None, None
    for clip, row in LINES:
        text = verse.clean(lyr[clip])
        words = R.clean_words(text)
        n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
        mel = [m for r in vic[row:row + 2] for m in r[3]]
        notes = [(m + shift, d) for m, d in verse.fit(verse.notes_for(mel), n)]
        score = {"text": " ".join(words), "bpm": 60 / S.QUARTER, "style": "pop",
                 "notes": [["-", "rest", 0.15 / S.QUARTER]] + score_notes(words, cmu, notes)}
        best = None
        for t in range(takes):
            res = rt.sing(score, voice, seed=t)
            a = np.asarray(res.audio, dtype=np.float32).reshape(-1)
            errs = None
            if takes > 1:  # Whisper on a copy resampled to the renderer's rate (word_errors assumes R.SR)
                up = np.interp(np.arange(0, len(a), res.sample_rate / R.SR), np.arange(len(a)), a)
                errs = R.word_errors(text, (np.clip(up, -1, 1) * 32767).astype(np.int16))[0]
            if best is None or (errs is not None and errs < best[1]):
                best = (a, errs)
            if errs == 0:
                break
        a, sr = best[0], res.sample_rate
        if mix is None:
            mix = np.zeros(int((row_time(vic, LAST_ROW + 1) + 2.0) * sr), dtype=np.float32)
        s = int((row_time(vic, row) - LEAD) * sr)
        mix[s:s + len(a)] += a[:len(mix) - s]
        print(voice, clip, "done", "" if best[1] is None else f"misheard {best[1]}", flush=True)
    pcm = (mix / float(np.abs(mix).max()) * 0.8 * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
    print(out, sr)


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 3, int(a[4]) if len(a) > 4 else -24, float(a[5]) if len(a) > 5 else 0.0)

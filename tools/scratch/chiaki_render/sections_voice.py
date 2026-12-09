"""Scratch: verse 1, chorus 1 (E lines) and verse 2 with a DiffSinger bank, on the game's clock, so the output lines up
with `gd.py listen victory 46 OUT --novox` from 0 s (same layout as scylla_run/sing_sections.py).
Best of BEST_OF takes (default 3) per line, scored by Whisper with the lyric's names as a spelling hint.
Usage: python3 -I sections_voice.py VOICE OUT.wav   (VOICE: lem | chiaki | hanami[:Root|Fragrance|Nectar])
Env: BEST_OF (3), SHIFT (semitones; default the bank's best octave), GENDER (-1..1, formants -5..+5 st; CHiAKi/Hanami),
ONLY (comma-separated clip ids, e.g. A0,E0), WARP (CHiAKi: <1 moves formants further down on the mel, e.g. 0.88),
VOC_F0 (CHiAKi: f0 factor at the vocoder only, 0.5 = an octave down after the acoustic model),
MATCH_END=1 (end each line's last note where the in-game clip stops singing, measured from audio/vox/<clip>.ogg),
M_<NAME> (any adapter constant, e.g. M_ACOUSTIC_STEPS=20, M_TENSION_OFFSET=0.5, M_BREATH_OFFSET=-0.5)
Lyric text never printed."""
import json, os, re, sys, wave
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "render_lem_helpers"))
sys.path.insert(0, os.path.join(HERE, "..", "scylla_run"))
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

if os.environ.get("GENDER") and voice.split(":")[0] in ("chiaki", "hanami"):
    M.GENDER = float(os.environ["GENDER"])
if os.environ.get("WARP") and voice.startswith("chiaki"):
    M.MEL_WARP = float(os.environ["WARP"])
if os.environ.get("VOC_F0") and voice.startswith("chiaki"):
    M.VOC_F0 = float(os.environ["VOC_F0"])
for k, v in os.environ.items():  # M_<NAME>=value sets any adapter constant, e.g. M_ACOUSTIC_STEPS=20, M_TENSION_OFFSET=0.5
    if k.startswith("M_") and hasattr(M, k[2:]):
        setattr(M, k[2:], type(getattr(M, k[2:]))(float(v)))
# same line table and clock as the Scylla script (no Scylla import: its runtime is not needed here)
LINES = [("A0", 1), ("A2", 3), ("A4", 5), ("A6", 7),
         ("E0", 10), ("E1", 12), ("E2", 14), ("E3", 16),
         ("C0", 19), ("C2", 21), ("C4", 23), ("C6", 25)]
LAST_ROW, START = 26, 0.08
if os.environ.get("ONLY"):
    LINES = [x for x in LINES if x[0] in os.environ["ONLY"].split(",")]


def row_time(vic, row):
    return START + sum(8 if int(vic[i][17]) == 1 else 16 for i in range(row)) * verse.VE


def game_end(clip):
    """Seconds after the line's first bar where the in-game clip's singing stops (100-4000 Hz band, 25 dB under its peak)."""
    import librosa
    vox = json.load(open(verse.D + "data_vox.json"))
    f = os.path.join(verse.D, "..", "audio", "vox", clip + ".ogg")
    if clip not in vox or not os.path.exists(f):
        return None
    y, sr_ = librosa.load(f, sr=16000)
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=160)) ** 2
    fr = librosa.fft_frequencies(sr=16000, n_fft=1024)
    e = 10 * np.log10(S[(fr > 100) & (fr < 4000)].sum(0) + 1e-10)
    loud = np.nonzero(e - e.max() > -25)[0]
    return loud[-1] * 160 / 16000 - vox[clip][1] if loud.size else None


lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
vic = json.load(open(verse.D + "data_victory.json"))
names = sorted({w for c, _ in LINES for i, w in enumerate(re.sub(r"[^A-Za-z' ]+", " ", lyr[c]).split()) if i > 0 and w[0].isupper()})
HINT = " ".join(names)
cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]]); cmu.setdefault("hes", [["HH", "IY1", "Z"]])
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
R.BEST_OF = int(os.environ.get("BEST_OF", 3))
R.REST_S = 0.15
mel_all = [m for r in vic[1:LAST_ROW + 1] for m in r[3]]
shift = int(os.environ["SHIFT"]) if os.environ.get("SHIFT") else R.best_octave(mel_all)  # one octave for all three sections
print(voice, "octave shift", shift, flush=True)
sr = R.SR
mix = np.zeros(int((row_time(vic, LAST_ROW + 1) + 2.0) * sr), dtype=np.float32)
heard = total = 0
for clip, row in LINES:
    text = verse.clean(lyr[clip])
    n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
    mel = [m for r in vic[row:row + 2] for m in r[3]]
    notes = [(m + shift, d) for m, d in verse.fit(verse.notes_for(mel), n)]
    if os.environ.get("MATCH_END"):
        end = game_end(clip)
        start_last = sum(d for _, d in notes[:-1])
        if end:  # the last note ends with the game's singer, but is never shorter than 0.2 s
            notes[-1] = (notes[-1][0], min(notes[-1][1], max(0.2, end - start_last)))
    pcm, _, _, errs, nw = R.render_best(R.cache_dir(), text, notes, cmu=cmu)
    if errs is not None:
        heard += nw - errs; total += nw
    print(voice, clip, "recognised", "not scored" if errs is None else f"{nw - errs}/{nw}", flush=True)
    x = pcm.astype(np.float32) / 32767
    s = int((row_time(vic, row) - R.REST_S) * sr)
    mix[s:s + len(x)] += x[:len(mix) - s]
pcm = (mix / float(np.abs(mix).max()) * 0.8 * 32767).astype(np.int16)
with wave.open(out, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
print(out, sr, f"words recognised {heard}/{total}")

"""Scratch: write SemBridge SVS request JSONs for verse 1, chorus 1 and verse 2 (one per lyric line), sung in the voice of
the game's original solo vocal clips (A0 + A2 from before the choir commit b4fbb53) as the reference.
Run with the system python (needs cmudict and the Lem helpers); the model itself runs in the SemBridge venv (run.py).
Usage: python3 make_requests.py OUT_DIR [SHIFT]   Lyric text is written to the JSONs, never printed."""
import json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "render_lem_helpers"))
import verse
R = verse.R
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
out = os.path.abspath(sys.argv[1]); shift = int(sys.argv[2]) if len(sys.argv) > 2 else -36
os.makedirs(out, exist_ok=True)
vic = json.load(open(verse.D + "data_victory.json"))
lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
vox = json.load(open(verse.D + "data_vox.json"))
cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]]); cmu.setdefault("hes", [["HH", "IY1", "Z"]])
LINES = [("A0", 1), ("A2", 3), ("A4", 5), ("A6", 7), ("E0", 10), ("E1", 12), ("E2", 14), ("E3", 16),
         ("C0", 19), ("C2", 21), ("C4", 23), ("C6", 25)]
LEAD, GAP = 0.15, 0.3


def row_time(row):
    return 0.08 + sum(8 if int(vic[i][17]) == 1 else 16 for i in range(row)) * verse.VE


def game_end(clip):
    """Seconds after the line's bar where the in-game clip stops singing (W217)."""
    import librosa
    y, _ = librosa.load(os.path.join(ROOT, "godot", "hula", "audio", "vox", clip + ".ogg"), sr=16000)
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=160)) ** 2
    fr = librosa.fft_frequencies(sr=16000, n_fft=1024)
    e = 10 * np.log10(S[(fr > 100) & (fr < 4000)].sum(0) + 1e-10)
    loud = np.nonzero(e - e.max() > -25)[0]
    return loud[-1] * 160 / 16000 - vox[clip][1]


def line_notes(clip, row, match_end=True):
    """[<SP> lead] + one note per syllable (a word's later syllables continue it, note_type 3) + [<SP> gap]."""
    text = verse.clean(lyr[clip]); words = R.clean_words(text)
    n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
    mel = [m for r in vic[row:row + 2] for m in r[3]]
    fit = [(m + shift, d) for m, d in verse.fit(verse.notes_for(mel), n)]
    if match_end:
        start_last = sum(d for _, d in fit[:-1])
        fit[-1] = (fit[-1][0], min(fit[-1][1], max(0.2, game_end(clip) - start_last)))
    notes, i = [{"text": "<SP>", "pitch": 0, "duration": LEAD, "note_type": 1}], 0
    for w in words:
        k = max(1, sum(R.is_vowel(p) for p in R.line_to_phones(w, cmu)))
        for j in range(k):
            m, d = fit[i]; i += 1
            notes.append({"text": w, "pitch": int(m), "duration": round(float(d), 4), "note_type": 2 if j == 0 else 3})
    assert i == len(fit)
    notes.append({"text": "<SP>", "pitch": 0, "duration": GAP, "note_type": 1})
    return notes


# reference: the solo originals of A0 and A2, sung at -36 on the same grid with a 0.15 s lead-in
import soundfile as sf, librosa
ref_notes, ref_audio = [], []
for clip, row in [("A0", 1), ("A2", 3)]:
    raw = subprocess.run(["git", "-C", ROOT, "show", f"b4fbb53^:godot/hula/audio/vox/{clip}.ogg"], capture_output=True, check=True).stdout
    tmp = os.path.join(out, f"_ref_{clip}.ogg"); open(tmp, "wb").write(raw)
    y, sr = librosa.load(tmp, sr=44100); os.remove(tmp)
    ns = line_notes(clip, row, match_end=False)[:-1]
    sung = sum(n["duration"] for n in ns)
    tail = max(0.05, len(y) / sr - sung)
    ns.append({"text": "<SP>", "pitch": 0, "duration": round(tail, 4), "note_type": 1})
    ref_notes += ns; ref_audio.append(y)
sf.write(os.path.join(out, "reference.wav"), np.concatenate(ref_audio), 44100)
import importlib.util  # load the formatter file alone: importing the sembridge package pulls in torch models
_spec = importlib.util.spec_from_file_location("sb_tok", os.path.expanduser("~/.cache/hula-render/sembridge/repo/sembridge/tokenizer.py"))
_tok = importlib.util.module_from_spec(_spec); sys.modules["sb_tok"] = _tok; _spec.loader.exec_module(_tok)
format_svs_notes = _tok.format_svs_notes
prompt_text = format_svs_notes(ref_notes)
# plain transcript of the same reference, for prompt_task "speech" (run.py PROMPT_TASK=speech)
open(os.path.join(out, "reference_plain.txt"), "w").write(" ".join(n["text"] for n in ref_notes if n["text"] != "<SP>" and n["note_type"] != 3))
for clip, row in LINES:
    notes = line_notes(clip, row)
    T = sum(n["duration"] for n in notes)
    req = {"task": "svs", "notes": notes, "prompt_audio": "reference.wav", "prompt_text": prompt_text,
           "prompt_task": "singing",
           "generation": {"seed": 42, "flow_steps": 20, "cfg_value": 2.0, "temperature": 1.0,
                          "min_new_patches": int(0.8 * T / 0.08), "max_new_patches": int(1.3 * T / 0.08) + 5}}
    json.dump(req, open(os.path.join(out, f"{clip}.json"), "w"), indent=1)
json.dump({c: row_time(r) - LEAD for c, r in LINES}, open(os.path.join(out, "placement.json"), "w"), indent=1)
print(f"wrote {len(LINES)} requests + reference.wav ({sum(len(a) for a in ref_audio) / 44100:.1f} s) to {out}")

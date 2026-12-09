"""Scratch: SoulX-Singer metadata for (1) a male VocalSet reference ("Row, row, row your boat", CC BY 4.0, Wilkins et al.
2018) and (2) verse 1, chorus 1 and verse 2 as one target file, one segment per lyric line on the game clock.
Run with the system python (Whisper, cmudict, the Lem helpers). Lyric text goes into the JSONs, never to stdout.
Usage: python3 make_meta.py REF.wav OUT_DIR [SHIFT] [REF_SECONDS]
ALIGN=file.json: hand word alignment [[word, start, end], ...] instead of Whisper (REF_SECONDS is then the cut point).
m5_row_align.json is the one for VocalSet m5 row_vibrato, read off the pyin pitch steps and onsets."""
import json, os, re, sys
import numpy as np, librosa, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "render_lem_helpers"))
import verse
R = verse.R
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ref_wav, out = sys.argv[1], os.path.abspath(sys.argv[2])
shift = int(sys.argv[3]) if len(sys.argv) > 3 else -24
ref_s = float(sys.argv[4]) if len(sys.argv) > 4 else 7.5
os.makedirs(out, exist_ok=True)
SR, HOP = 24000, 480  # SoulX-Singer config: 24 kHz, 50 f0 frames a second
cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K", "AH0", "Z"]]); cmu.setdefault("hes", [["HH", "IY1", "Z"]]); cmu.setdefault("woah", [["W", "OW1"]])
cmu["im"] = [["AY1", "M"]]                      # the lyrics write "im" for "I'm"; CMU has IH1 M
cmu["retard"] = [["R", "IY1", "T", "AA2", "R", "D"]]  # the noun ("REE-tard"), as in the Piper respell


def phon(w):
    pr = cmu.get(w.lower()) or cmu.get(w.lower().strip("'"))
    return "en_" + "-".join(pr[0])


def nsyl(w):
    return max(1, sum(p[-1].isdigit() for p in cmu.get(w.lower(), [["AH0"]])[0]))


def f0_track(y):
    f0, vf, _ = librosa.pyin(y, fmin=60, fmax=600, sr=SR, frame_length=1920, hop_length=HOP)
    return np.where(vf, f0, 0.0)


# ---- reference: the first REF_SECONDS of the excerpt, cut at a pause
y, _ = librosa.load(ref_wav, sr=SR)
LYRIC = "row row row your boat gently down the stream merrily merrily merrily merrily life is but a dream".split()
if os.environ.get("ALIGN"):
    ws = [tuple(w) for w in json.load(open(os.environ["ALIGN"]))]
    cut = ref_s
else:
  import whisper
  asr = whisper.load_model("small.en")
  r = asr.transcribe(y.astype(np.float32), language="en", fp16=False, temperature=0.0, word_timestamps=True,
                   condition_on_previous_text=False, initial_prompt="Row, row, row your boat, gently down the stream.")
  ws = [(re.sub(r"[^a-z']", "", w["word"].lower()), w["start"], w["end"]) for s in r["segments"] for w in s["words"]]
  ws = [w for w in ws if w[0]]
  cut = max([e for _, _, e in ws if e <= ref_s] or [ref_s])
  ws = [w for w in ws if w[2] <= cut + 1e-6]
y = y[:int((cut + (0 if os.environ.get("ALIGN") else 0.25)) * SR)]
f0 = f0_track(y)
t = (np.arange(len(f0)) * HOP) / SR
dur, text, ph, pitch, ntype = [], [], [], [], []
def add(d, tx, p, pi, ty):
    dur.append(round(max(0.02, d), 3)); text.append(tx); ph.append(p); pitch.append(int(pi)); ntype.append(ty)
pos = 0.0
for word, s, e in ws:
    if s - pos > 0.05:
        add(s - pos, "<SP>", "<SP>", 0, 1)
    else:
        s = pos
    k = nsyl(word); edges = np.linspace(s, e, k + 1)
    for j in range(k):
        m = f0[(t >= edges[j]) & (t < edges[j + 1]) & (f0 > 0)]
        mid = int(round(69 + 12 * np.log2(np.median(m) / 440))) if m.size else (pitch[-1] if pitch and pitch[-1] else 50)
        add(edges[j + 1] - edges[j], word, phon(word), mid, 2 if j == 0 else 3)
    pos = e
add(len(y) / SR - pos, "<SP>", "<SP>", 0, 1)
sf.write(os.path.join(out, "prompt.wav"), y, SR)
prompt = [{"index": "vocalset_ref", "language": "English", "time": [0, int(len(y) / SR * 1000)],
           "duration": " ".join(map(str, dur)), "text": " ".join(text), "phoneme": " ".join(ph),
           "note_pitch": " ".join(map(str, pitch)), "note_type": " ".join(map(str, ntype)),
           "f0": " ".join(f"{x:.1f}" for x in f0)}]
json.dump(prompt, open(os.path.join(out, "prompt.json"), "w"))
print(f"reference: {len(y) / SR:.1f} s, {len(ws)} words recognised of the first {len([w for w in LYRIC][:len(ws)])}, "
      f"{sum(1 for x in ntype if x != 1)} notes, pitch {min(p for p in pitch if p)}-{max(pitch)}")

# ---- target: 12 lines, each a segment at its game-clock time (lead-in 0.15 s before the bar)
vic = json.load(open(verse.D + "data_victory.json"))
lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
vox = json.load(open(verse.D + "data_vox.json"))
WT = json.load(open(verse.D + "data_word_timing.json"))["lines"]
WT = WT if isinstance(WT, dict) else {}
LINES = [("A0", 1), ("A2", 3), ("A4", 5), ("A6", 7), ("E0", 10), ("E1", 12), ("E2", 14), ("E3", 16),
         ("C0", 19), ("C2", 21), ("C4", 23), ("C6", 25)]
if os.environ.get("LINES"):  # e.g. LINES=A0:1,A2:3 (clip:row of its first bar)
    LINES = [(c, int(r)) for c, r in (x.split(":") for x in os.environ["LINES"].split(","))]
LEAD, GAP = 0.15, 0.3
row_time = lambda row: 0.08 + sum(8 if int(vic[i][17]) == 1 else 16 for i in range(row)) * verse.VE


def game_end(clip):
    # OLD_VOX: a folder of the original clips (git show HEAD:...), for lines already replaced; E3fin ends like E3
    src = os.environ.get("OLD_VOX") or os.path.join(ROOT, "godot", "hula", "audio", "vox")
    clip = clip[:-3] if clip.endswith("fin") else clip
    g, _ = librosa.load(os.path.join(src, clip + ".ogg"), sr=16000)
    S = np.abs(librosa.stft(g, n_fft=1024, hop_length=160)) ** 2
    fr = librosa.fft_frequencies(sr=16000, n_fft=1024)
    e = 10 * np.log10(S[(fr > 100) & (fr < 4000)].sum(0) + 1e-10)
    loud = np.nonzero(e - e.max() > -25)[0]
    return loud[-1] * 160 / 16000 - vox[clip][1]  # (clip is the base id here)


WORDNOTE = os.environ.get("WORDNOTE", "0") == "1"  # GRID only: one note per word with all its phonemes (SoulX's own examples)
segs = []
for clip, row in LINES:
    words = R.clean_words(verse.clean(lyr[clip]))
    n = sum(nsyl(w) for w in words)
    mel = [m for rr in vic[row:row + 2] for m in rr[3]]
    fit = [(m + shift, d) for m, d in verse.fit(verse.notes_for(mel), n)]
    if os.environ.get("GRID", "0") == "1":
        # the old singers' pace: one word every 0.42 s (data_word_timing onsets; the E lines measured the same),
        # syllables share their word's slot, pitch = the melody note sounding at the syllable's start,
        # the last word runs to where the old singer stopped (floor 0.4 s so final consonants fit)
        ons = (WT.get(clip) or {}).get("onsets") or [0.42 * k for k in range(len(words))]
        mn = verse.notes_for(mel); edges = np.cumsum([0] + [d for _, d in mn])
        at = lambda x: mn[min(len(mn) - 1, int(np.searchsorted(edges, x + 1e-6, side="right") - 1))][0] + shift
        end = max(ons[-1] + 0.4, game_end(clip))
        fit = []
        for k, w in enumerate(words):
            a = ons[k]; b = ons[k + 1] if k + 1 < len(words) else end; ks = 1 if WORDNOTE else nsyl(w)
            sl = [(b - a) / ks] * ks if k + 1 < len(words) or ks == 1 else [0.21] * (ks - 1) + [b - a - 0.21 * (ks - 1)]
            x = a
            for d in sl:
                fit.append((at(x), d)); x += d
    start_last = sum(d for _, d in fit[:-1])
    if os.environ.get("GRID", "0") == "1":
        pass
    elif os.environ.get("MATCH_END", "1") == "1":  # end where the old in-game singer stopped
        fit[-1] = (fit[-1][0], min(fit[-1][1], max(0.2, game_end(clip) - start_last)))
    else:  # keep the melody's own lengths; the last note stops by 3.10 s so it fits the 3.36 s clip (0.15 s lead)
        fit[-1] = (fit[-1][0], min(fit[-1][1], max(0.2, 3.10 - start_last)))
    dur, text, ph, pitch, ntype = [LEAD], ["<SP>"], ["<SP>"], [0], [1]
    i = 0
    for w in words:
        for j in range(1 if WORDNOTE else nsyl(w)):
            m, d = fit[i]; i += 1
            dur.append(round(d, 3)); text.append(w); ph.append(phon(w)); pitch.append(int(m)); ntype.append(2 if j == 0 else 3)
    dur.append(GAP); text.append("<SP>"); ph.append("<SP>"); pitch.append(0); ntype.append(1)
    t0 = row_time(row) - LEAD
    segs.append({"index": clip, "language": "English", "time": [int(t0 * 1000), int((t0 + sum(dur)) * 1000)],
                 "duration": " ".join(map(str, dur)), "text": " ".join(text), "phoneme": " ".join(ph),
                 "note_pitch": " ".join(map(str, pitch)), "note_type": " ".join(map(str, ntype)), "f0": ""})
json.dump(segs, open(os.path.join(out, "target.json"), "w"))
print(f"target: {len(segs)} lines, ends at {segs[-1]['time'][1] / 1000:.1f} s, pitch {min(int(p) for s in segs for p in s['note_pitch'].split() if int(p))}-{max(int(p) for s in segs for p in s['note_pitch'].split())}")

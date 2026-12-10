#!/usr/bin/env python3
"""Headless renderer for the Lem DiffSinger DS 2.5 ONNX voicebank.

Pipeline, following openvpi/DiffSinger's own inference rules:
  words -> ARPAbet (cmudict) -> en/ phonemes, grouped at vowel onsets
  -> duration model (dsdur): phone lengths, rescaled to fill each note
  -> variance model (dsvariance): voicing and tension, from the pitch in MIDI
  -> acoustic model: mel, from f0 in Hz
  -> PC-NSF-HiFiGAN vocoder: waveform

Units matter: the variance model's `pitch` input is MIDI; the acoustic model
and the vocoder take f0 in Hz. Mixing them up (Hz into the variance model)
smears voicing and tension and makes the voice rattly and mushy.

Needs the files that scripts/setup-render.sh puts in the cache:
  lem_v2_5/                                          (Lem DS 2.5 bank)
  pc_nsf_hifigan_44.1k_hop512_128bin_2025.02.oudep   (vocoder, a zip)

Example:
  python3 tools/render_lem.py --out renders --text "hello" --notes "62:0.35,59:0.6"
"""
import argparse
import json
import os
import re
import sys
import wave
import zipfile

import cmudict
import numpy as np
import onnxruntime as ort

SR = 44100
HOP = 512
FRAME_S = HOP / SR
REST_S = 0.25        # leading rest; the line's first consonants sit inside it
SMOOTH_S = 0.06      # pitch transition width (DiffSinger's midi_smooth_width)
FADE_S = 0.005       # fade at both ends of the output
SPEAKER = "Quoll"    # each model folder has its own embedding file for this name
DEPTH = 0.6          # acoustic depth; the bank's max_depth is 0.6
STEPS = 20           # sampling steps for the variance and acoustic models (see VARIANCE_STEPS, ACOUSTIC_STEPS)
VARIANCE_STEPS = 20    # None = STEPS
ACOUSTIC_STEPS = 10    # halved: on CHiAKi 20/10 cost no measurable clarity and saved ~20% (W209, W210); untested on Lem
VOC_NAME = "pc_nsf_hifigan_44.1k_hop512_128bin_2025.02"
RANGE_MIDI = (45, 74)  # bank readme: realistic range A2-D5 (usable E2-F#5)

# Expression: a flat pitch line and a pressed voice are what sound robotic and harsh.
VIBRATO_ST = 0.35      # vibrato depth, semitones (peak)
VIBRATO_HZ = 5.5       # vibrato rate
VIBRATO_DELAY_S = 0.22  # vibrato starts this long into a note...
VIBRATO_FADE_S = 0.25   # ...and fades in over this long
VIBRATO_MIN_S = 0.35    # notes shorter than this get no vibrato
DRIFT_ST = 0.08        # slow random pitch drift, semitones (rms)
# Added to the predicted tension; negative = softer, less pressed. Measured on verse 1
# (energy 2.5-6 kHz vs 0.1-2.5 kHz): 0 -> -12.6 dB, -1.5 -> -16.5 dB, -3 -> -22.2 dB.
TENSION_OFFSET = -1.5
# Formant shift, -1..1 -> -5..+5 semitones (the model's key-shift embedding). Negative =
# lower formants: a deeper, fuller voice; positive = thinner and more nasal.
# Measured on verse 1 (LPC median formants): 0 -> F1 530 / F2 1713 Hz; -0.5 -> 467 / 1474 Hz;
# -0.75 moves little further and is less stable.
GENDER = -0.5

# Register: the voice sounds best from A2 to C5 (bank statistics). Melodies are moved by whole
# octaves only (so they stay in key with the backing) to put their median near this note.
FULL_VOWEL_S = 0.0     # a schwa (ax) on a note at least this long is sung as a full ah; 0 = off
VELOCITY = 1.0         # acoustic consonant velocity; above 1 = quicker, crisper consonants
BEST_MIDI = (45, 72)
TARGET_MEDIAN = 57  # A3; the lower middle of the best range
EN_VOWELS = {"ah", "ax", "aa", "ae", "ao", "aw", "ay", "eh", "er", "ey", "ih", "iy", "ow", "oy", "uh", "uw", "oh"}

# Take selection: each render is a random take, and takes differ a lot in how clearly the
# words come through. Rendering several and keeping the one a speech recogniser understands
# best cut misheard words on verse 1 from 21% (average take) to 7% (best of 6).
BEST_OF = 6
ASR_MODEL = "small.en"  # Whisper model used to score takes

_SESSIONS = {}
_CMU = None
_ASR = None


def cache_dir():
    return os.environ.get("HULA_RENDER_CACHE", os.path.join(os.path.expanduser("~"), ".cache", "hula-render"))


def session(path):
    """Load each ONNX model once per process."""
    if path not in _SESSIONS:
        _SESSIONS[path] = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
    return _SESSIONS[path]


def cmu_dict():
    global _CMU
    if _CMU is None:
        _CMU = cmudict.dict()
    return _CMU


def vocoder_path(cache):
    """Extract the vocoder ONNX from the downloaded .oudep zip (once) and return its path."""
    onnx = os.path.join(cache, "voc", VOC_NAME + ".onnx")
    if not os.path.exists(onnx):
        os.makedirs(os.path.dirname(onnx), exist_ok=True)
        zipfile.ZipFile(os.path.join(cache, VOC_NAME + ".oudep")).extract(VOC_NAME + ".onnx", os.path.dirname(onnx))
    return onnx


def arpa_to_en(phones):
    """ARPAbet phones -> en/ symbols. Stress is stripped; unstressed AH becomes ax."""
    out = []
    for ph in phones:
        stressed = ph[-1] in "12"
        base = ph.rstrip("012")
        out.append("en/" + ("ax" if base == "AH" and not stressed else base.lower()))
    return out


def clean_words(text):
    return re.sub(r"[^A-Za-z' ]+", " ", text).lower().split()


def line_to_phones(text, cmu=None):
    cmu = cmu if cmu is not None else cmu_dict()
    phones = []
    for word in clean_words(text):
        prons = cmu.get(word) or cmu.get(word.strip("'"))
        if not prons:
            raise SystemExit(f"no pronunciation for {word!r}")
        phones.extend(arpa_to_en(prons[0]))
    return phones


def is_vowel(name):
    return "/" in name and name.split("/")[1] in EN_VOWELS


def group_phones(phones, n_notes):
    """Tokens and their group: group 0 is the rest plus the consonants before the
    first vowel; group k (k >= 1) is vowel k and the consonants after it, up to
    the next vowel. So every vowel starts exactly on its note."""
    names = ["SP"] + phones
    group = [0]
    g = 0
    for p in phones:
        if is_vowel(p):
            g += 1
        group.append(g)
    if g != n_notes:
        raise SystemExit(f"{g} syllables but {n_notes} notes")
    return names, group


def to_frames(seconds):
    """Seconds -> whole frames per item, rounding the running total so no time is lost."""
    edges = np.round(np.cumsum([0.0] + list(seconds)) / FRAME_S).astype(np.int64)
    return np.maximum(np.diff(edges), 1)


def fit_durations(pred, group, word_frames):
    """DiffSinger's RhythmRegulator: scale predicted phone lengths so each group fills its frames."""
    pred = np.maximum(np.asarray(pred, dtype=np.float64), 1e-3)
    group = np.asarray(group)
    out = np.zeros(len(pred), dtype=np.int64)
    for g, total in enumerate(word_frames):
        idx = np.where(group == g)[0]
        scaled = pred[idx] * (total / pred[idx].sum())
        edges = np.round(np.concatenate([[0.0], np.cumsum(scaled)])).astype(np.int64)
        d = np.diff(edges)
        # every phone gets at least one frame; take it from the longest phone in the group
        while (d < 1).any() and d.max() > 1:
            d[np.argmin(d)] += 1
            d[np.argmax(d)] -= 1
        out[idx] = d
    return out


def best_octave(midis):
    """Whole-octave shift (semitones) that puts these notes in the voice's best register.

    Prefers shifts that keep every note inside BEST_MIDI, then the median closest to
    TARGET_MEDIAN. Call it once on a whole song or section, not per line, so every
    line lands in the same octave.
    """
    midis = np.asarray([m for m in midis if m > 0], dtype=np.float64)
    if midis.size == 0:
        return 0

    def score(shift):
        lo, hi = midis.min() + shift, midis.max() + shift
        outside = max(0.0, BEST_MIDI[0] - lo) + max(0.0, hi - BEST_MIDI[1])
        return (outside, abs(np.median(midis) + shift - TARGET_MEDIAN))

    return min(range(-48, 49, 12), key=score)


def midi_hz(m):
    return 440.0 * 2 ** ((np.asarray(m, dtype=np.float64) - 69) / 12.0)


def smooth_pitch(midi):
    """Hann-window smoothing of the stepped note curve, so notes glide instead of jumping."""
    w = max(3, int(round(SMOOTH_S / FRAME_S)) | 1)
    k = np.hanning(w + 2)[1:-1]
    k /= k.sum()
    pad = np.pad(midi, (w // 2, w // 2), mode="edge")
    return np.convolve(pad, k, mode="valid")


def expression(frame_group, word_frames, seed):
    """Pitch offsets in semitones per frame: delayed vibrato on held notes plus slow drift.

    frame_group: the group (0 = leading rest, k = note k) of every frame.
    """
    n = len(frame_group)
    fps = 1.0 / FRAME_S
    starts = np.concatenate([[0], np.cumsum(word_frames)[:-1]])
    rng = np.random.default_rng(seed)
    out = np.zeros(n)
    for g in range(1, len(word_frames)):
        idx = np.where(frame_group == g)[0]
        if len(idx) == 0 or word_frames[g] / fps < VIBRATO_MIN_S:
            continue
        t = (idx - starts[g]) / fps
        env = np.clip((t - VIBRATO_DELAY_S) / VIBRATO_FADE_S, 0.0, 1.0)
        rate = VIBRATO_HZ * (1.0 + rng.uniform(-0.06, 0.06))  # no two notes wobble identically
        out[idx] += VIBRATO_ST * env * np.sin(2 * np.pi * rate * t)
    if DRIFT_ST > 0:
        # low-passed noise (about 1.5 Hz), scaled to DRIFT_ST rms
        noise = rng.standard_normal(n + 64)
        w = int(fps / 1.5) | 1
        k = np.hanning(w + 2)[1:-1]
        drift = np.convolve(noise, k / k.sum(), mode="same")[32:32 + n]
        drift *= DRIFT_ST / (drift.std() or 1.0)
        out += drift
    return out


def cast(sess, name, arr):
    t = next(i for i in sess.get_inputs() if i.name == name).type
    if "float" in t:
        return np.asarray(arr, dtype=np.float32)
    if "int64" in t:
        return np.asarray(arr, dtype=np.int64)
    if "int32" in t:
        return np.asarray(arr, dtype=np.int32)
    if "bool" in t:
        return np.asarray(arr, dtype=np.bool_)
    return arr


def run(sess, feeds):
    return sess.run(None, {k: cast(sess, k, v) for k, v in feeds.items()})


def render(cache, text, notes, seed=0, cmu=None):
    """Cached render(): identical input and identical renderer source give the stored output.
    The key covers this file's source, so any code or constant change re-renders. HULA_NO_RENDER_CACHE=1 skips it."""
    if os.environ.get("HULA_NO_RENDER_CACHE"):
        return _render(cache, text, notes, seed, cmu)
    import hashlib
    src = open(os.path.abspath(__file__), "rb").read()
    knobs = sorted((k, v) for k, v in globals().items() if k.isupper() and isinstance(v, (int, float, str, bool, tuple, type(None))))
    key = hashlib.sha1(src + repr((text, [(int(m), float(d)) for m, d in notes], seed, knobs)).encode()).hexdigest()[:24]
    path = os.path.join(cache, "out", key + ".npz")
    if os.path.exists(path):
        z = np.load(path, allow_pickle=False)
        return z["pcm"], [str(x) for x in z["names"]], int(z["frames"])
    pcm, names, frames = _render(cache, text, notes, seed, cmu)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    np.savez(path, pcm=pcm, names=np.array(names, dtype=str), frames=frames)
    return pcm, names, frames


def _render(cache, text, notes, seed=0, cmu=None):
    """Render one line. notes: [(midi, seconds)], one per syllable. Returns (int16 pcm, token names, frames)."""
    bank = os.path.join(cache, "lem_v2_5")
    bad = sorted({m for m, _ in notes if not RANGE_MIDI[0] <= m <= RANGE_MIDI[1]})
    if bad:
        print(f"warning: notes {bad} are outside the bank's realistic range A2-D5 "
              f"(MIDI {RANGE_MIDI[0]}-{RANGE_MIDI[1]}); transpose the melody", file=sys.stderr)
    names, group = group_phones(line_to_phones(text, cmu), len(notes))
    if FULL_VOWEL_S > 0:
        # A held schwa sounds slurred; singers open it to a full vowel on long notes.
        names = ["en/ah" if n == "en/ax" and notes[g - 1][1] >= FULL_VOWEL_S else n
                 for n, g in zip(names, group)]
    n_tok = len(names)

    phon = json.load(open(os.path.join(bank, "phonemes.json")))
    langs = json.load(open(os.path.join(bank, "languages.json")))
    tokens = np.array([[phon[n] for n in names]], dtype=np.int64)
    lang_ids = np.full((1, n_tok), langs["en"], dtype=np.int64)

    # Group lengths: the rest, then one per note.
    word_frames = to_frames([REST_S] + [d for _, d in notes])
    word_div = np.bincount(group, minlength=len(word_frames))
    group_midi = [notes[0][0]] + [m for m, _ in notes]  # the rest takes the first note's pitch
    ph_midi = np.array([[group_midi[g] for g in group]], dtype=np.int64)

    # 1. Duration model: predicted phone lengths, fitted to the groups.
    dur_lin = session(os.path.join(bank, "dsdur", "linguistic.onnx"))
    dur = session(os.path.join(bank, "dsdur", "duration_lem_26v.dur.onnx"))
    spk_dur = np.fromfile(os.path.join(bank, "dsdur", SPEAKER + ".emb"), dtype=np.float32)
    enc, masks = run(dur_lin, {"tokens": tokens, "languages": lang_ids,
                               "word_div": word_div[None, :], "word_dur": word_frames[None, :]})[:2]
    pred = run(dur, {"encoder_out": enc, "x_masks": masks, "ph_midi": ph_midi,
                     "spk_embed": np.broadcast_to(spk_dur, (1, n_tok, 256))})[0][0]
    ph_dur = fit_durations(pred, group, word_frames)[None, :]
    n_frames = int(ph_dur.sum())

    # 2. Pitch: stepped notes per group, smoothed. MIDI for the variance model, Hz for the rest.
    step = np.repeat([group_midi[g] for g in group], ph_dur[0]).astype(np.float64)
    frame_group = np.repeat(group, ph_dur[0])
    midi = (smooth_pitch(step) + expression(frame_group, word_frames, seed))[None, :]
    f0 = midi_hz(midi)

    # 3. Variance model: voicing and tension, predicted for every frame (retake = True).
    var_lin = session(os.path.join(bank, "dsvariance", "linguistic.onnx"))
    var = session(os.path.join(bank, "dsvariance", "pitch_variance_lem_25.variance.onnx"))
    spk_var = np.fromfile(os.path.join(bank, "dsvariance", SPEAKER + ".emb"), dtype=np.float32)
    encoder_out = run(var_lin, {"tokens": tokens, "languages": lang_ids, "ph_dur": ph_dur})[0]
    voicing, tension = run(var, {
        "encoder_out": encoder_out, "ph_dur": ph_dur, "pitch": midi,
        "voicing": np.zeros((1, n_frames)), "tension": np.zeros((1, n_frames)),
        "retake": np.ones((1, n_frames, 2), dtype=bool),
        "spk_embed": np.broadcast_to(spk_var, (1, n_frames, 256)),
        "steps": np.array(VARIANCE_STEPS or STEPS),
    })[:2]
    tension = tension + TENSION_OFFSET

    # 4. Acoustic model: mel from tokens, durations, f0 (Hz) and the predicted variances.
    aco = session(os.path.join(bank, "acoustic_lem_25.onnx"))
    spk_aco = np.fromfile(os.path.join(bank, SPEAKER + ".emb"), dtype=np.float32)
    # The diffusion noise comes from onnxruntime, so `seed` does not control the output;
    # each run is a new take.
    mel = run(aco, {
        "tokens": tokens, "languages": lang_ids, "durations": ph_dur, "f0": f0,
        "voicing": voicing, "tension": tension,
        "gender": np.full((1, n_frames), GENDER), "velocity": np.full((1, n_frames), VELOCITY),
        "spk_embed": np.broadcast_to(spk_aco, (1, n_frames, 256)),
        "depth": np.array(DEPTH), "steps": np.array(ACOUSTIC_STEPS or STEPS),
    })[0]

    # 5. Vocoder: the same Hz f0 the acoustic model saw.
    voc = session(vocoder_path(cache))
    wav = run(voc, {"mel": mel, "f0": f0})[0].reshape(-1).astype(np.float64)
    fade = int(FADE_S * SR)
    ramp = np.linspace(0.0, 1.0, fade)
    wav[:fade] *= ramp
    wav[-fade:] *= ramp[::-1]
    peak = float(np.max(np.abs(wav))) or 1.0
    return (wav / peak * 0.8 * 32767).astype(np.int16), names, n_frames


def _asr():
    """Load Whisper once; None if it is not installed."""
    global _ASR
    if _ASR is None:
        try:
            import whisper
        except ImportError:
            _ASR = False
        else:
            _ASR = whisper.load_model(ASR_MODEL)
    return _ASR or None


def word_errors(text, pcm):
    """Words of `text` a speech recogniser gets wrong in this take (edit distance), and the word count."""
    asr = _asr()
    x = pcm.astype(np.float32) / 32768
    x16 = np.interp(np.arange(0, len(x), SR / 16000), np.arange(len(x)), x).astype(np.float32)
    hyp = clean_words(asr.transcribe(x16, language="en", fp16=False, temperature=0.0,
                                     condition_on_previous_text=False)["text"])
    ref = clean_words(text)
    d = np.zeros((len(ref) + 1, len(hyp) + 1), dtype=int)
    d[:, 0] = range(len(ref) + 1)
    d[0, :] = range(len(hyp) + 1)
    for i in range(1, len(ref) + 1):
        for j in range(1, len(hyp) + 1):
            d[i, j] = min(d[i - 1, j] + 1, d[i, j - 1] + 1, d[i - 1, j - 1] + (ref[i - 1] != hyp[j - 1]))
    return int(d[-1, -1]), len(ref)


def render_best(cache, text, notes, best_of=None, cmu=None):
    """Render `best_of` takes and keep the one the recogniser understands best.

    Returns (pcm, token names, frames, misheard words, word count). Without Whisper it
    renders one take and returns None for the error count.
    """
    best_of = BEST_OF if best_of is None else best_of
    if best_of <= 1 or _asr() is None:
        if best_of > 1:
            print("warning: Whisper is not installed, so takes are not compared; "
                  "run scripts/setup-render.sh", file=sys.stderr)
        pcm, names, n_frames = render(cache, text, notes, 0, cmu)
        return pcm, names, n_frames, None, len(clean_words(text))
    best = None
    for t in range(best_of):
        pcm, names, n_frames = render(cache, text, notes, t, cmu)
        errs, n_words = word_errors(text, pcm)
        if best is None or errs < best[3]:
            best = (pcm, names, n_frames, errs, n_words)
        if errs == 0:
            break
    return best


def main():
    global SPEAKER, TENSION_OFFSET, VIBRATO_ST, DRIFT_ST, GENDER
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="output directory for WAV files")
    ap.add_argument("--text", required=True, help="words to sing, e.g. 'hello'")
    ap.add_argument("--notes", required=True, help="one midi:seconds pair per syllable, e.g. '62:0.35,59:0.6'")
    ap.add_argument("--best-of", type=int, default=BEST_OF,
                    help="render this many takes and keep the clearest (needs Whisper); 1 = single take "
                         "(default %(default)s)")
    ap.add_argument("--cache", default=cache_dir(), help="cache dir from setup-render.sh")
    ap.add_argument("--speaker", default=SPEAKER, choices=["Quoll", "Civet", "Phascogale"])
    ap.add_argument("--tension", type=float, default=TENSION_OFFSET,
                    help="tension offset; negative = softer (default %(default)s)")
    ap.add_argument("--vibrato", type=float, default=VIBRATO_ST,
                    help="vibrato depth in semitones; 0 = off (default %(default)s)")
    ap.add_argument("--drift", type=float, default=DRIFT_ST,
                    help="slow pitch drift in semitones; 0 = off (default %(default)s)")
    ap.add_argument("--octave", default="auto",
                    help="semitones to move the notes ('auto' = whole octaves into the voice's "
                         "best register; 0 = as written)")
    ap.add_argument("--gender", type=float, default=GENDER,
                    help="formant shift -1..1; negative = deeper, less nasal (default %(default)s)")
    args = ap.parse_args()
    SPEAKER, TENSION_OFFSET, VIBRATO_ST, DRIFT_ST = args.speaker, args.tension, args.vibrato, args.drift
    GENDER = max(-1.0, min(1.0, args.gender))

    notes = []
    for item in args.notes.split(","):
        m, d = item.split(":")
        notes.append((int(m), float(d)))
    shift = best_octave([m for m, _ in notes]) if args.octave == "auto" else int(args.octave)
    if shift:
        print(f"moving notes by {shift:+d} semitones", file=sys.stderr)
        notes = [(m + shift, d) for m, d in notes]
    os.makedirs(args.out, exist_ok=True)
    stem = "_".join(clean_words(args.text)) or "line"
    pcm, names, n_frames, errs, n_words = render_best(args.cache, args.text, notes, args.best_of)
    path = os.path.join(args.out, f"{stem}.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    heard = "not scored" if errs is None else f"{n_words - errs}/{n_words} words recognised"
    print(path, "phones", " ".join(names), "frames", n_frames, "seconds", round(len(pcm) / SR, 3), heard)


if __name__ == "__main__":
    main()

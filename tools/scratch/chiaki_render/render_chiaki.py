"""Scratch: CHiAKi v1.7 (DiffSinger, OpenUtau bank) renderer, built on tools/render_lem.py helpers.

Pipeline: cmudict -> en/ phones -> duration model -> PITCH MODEL (this bank has a usable one)
-> variance model (breathiness, tension) -> acoustic model -> chiaki_vocoder (Apache-2.0).
Pitch units: pitch/variance models take MIDI; acoustic and vocoder take Hz.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", ".."))
import render_lem as R  # noqa: E402

BANK = __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "chiaki", "Chiaki")
EMB = 384
PITCH_MODEL = True       # False: hand-drawn pitch (smoothed notes + R.expression)
EXPR = 1.0               # pitch model expressiveness 0..1
PITCH_STEPS = 10         # bank readme: Acoustic 20, Variance 40, Pitch 10
VARIANCE_STEPS = 20       # halved from the readme's 40: no measurable loss (W209, W210), ~20% faster
ACOUSTIC_STEPS = 10
DEPTH = 0.3              # bank max_depth
GENDER = 0.0
VOC_F0 = 1.0             # f0 factor at the vocoder only (0.5 = an octave down after the acoustic model)
MEL_WARP = 1.0           # <1 moves the spectral envelope (formants) down by this factor before the vocoder; f0 untouched
VELOCITY = 1.0
TENSION_OFFSET = 0.0
BREATH_OFFSET = 0.0
CL_ONSET = False         # glottal stop (cl) before a word that starts with a vowel (not line start)
MIN_CONS_FRAMES = 0      # each consonant gets at least this many frames, taken from its vowel
FULL_VOWEL = False       # en/ax -> en/ah (a held schwa slurs)
PRON = {}                # word -> cmudict pronunciation index
BEST_MIDI = (55, 79)     # G3-G5
TARGET_MEDIAN = 67


def emb(sub):
    return np.fromfile(os.path.join(BANK, sub, "embeds", "chiaki.emb"), dtype=np.float32)


_LEM_BEST_OCTAVE = R.best_octave


def best_octave(midis):
    R.BEST_MIDI, R.TARGET_MEDIAN = BEST_MIDI, TARGET_MEDIAN
    return _LEM_BEST_OCTAVE(midis)


def line_phones(text, cmu):
    cmu = cmu if cmu is not None else R.cmu_dict()
    out = []
    for i, w in enumerate(R.clean_words(text)):
        prons = cmu.get(w) or cmu.get(w.strip("'"))
        if not prons:
            raise SystemExit(f"no pronunciation for word {i}")
        ph = R.arpa_to_en(prons[min(PRON.get(w, 0), len(prons) - 1)])
        ph = ["hh" if p == "en/hh" else p for p in ph]
        if FULL_VOWEL:
            ph = ["en/ah" if p == "en/ax" else p for p in ph]
        if CL_ONSET and i > 0 and R.is_vowel(ph[0]):
            ph = ["cl"] + ph
        out += ph
    return out


def min_consonants(ph_dur, names, group):
    d = ph_dur[0].copy()
    for g in set(group):
        idx = [i for i, x in enumerate(group) if x == g]
        v = next((i for i in idx if R.is_vowel(names[i])), None)
        if v is None:
            continue
        for i in idx:
            if i != v and d[i] < MIN_CONS_FRAMES:
                take = min(MIN_CONS_FRAMES - d[i], d[v] - 4)
                if take > 0:
                    d[i] += take
                    d[v] -= take
    return d[None, :]


def render(cache, text, notes, seed=0, cmu=None):
    f = os.path.join(BANK, "files")
    phones = line_phones(text, cmu)
    names, group = R.group_phones(phones, len(notes))
    n_tok = len(names)
    phon = json.load(open(os.path.join(f, "phonemes.json")))
    langs = json.load(open(os.path.join(f, "languages.json")))
    tokens = np.array([[phon[n] for n in names]], dtype=np.int64)
    lang_ids = np.array([[langs["en"] if n.startswith("en/") else 0 for n in names]], dtype=np.int64)

    word_frames = R.to_frames([R.REST_S] + [d for _, d in notes])
    word_div = np.bincount(group, minlength=len(word_frames))
    group_midi = [notes[0][0]] + [m for m, _ in notes]
    ph_midi = np.array([[group_midi[g] for g in group]], dtype=np.int64)

    # 1. durations
    enc, masks = R.run(R.session(os.path.join(f, "linguistic-dur.onnx")),
                       {"tokens": tokens, "languages": lang_ids,
                        "word_div": word_div[None, :], "word_dur": word_frames[None, :]})[:2]
    pred = R.run(R.session(os.path.join(f, "dur.onnx")),
                 {"encoder_out": enc, "x_masks": masks, "ph_midi": ph_midi,
                  "spk_embed": np.broadcast_to(emb("dsdur"), (1, n_tok, EMB))})[0][0]
    ph_dur = R.fit_durations(pred, group, word_frames)[None, :]
    if MIN_CONS_FRAMES:
        ph_dur = min_consonants(ph_dur, names, group)
    n_frames = int(ph_dur.sum())

    # 2. pitch (MIDI)
    step = np.repeat([group_midi[g] for g in group], ph_dur[0]).astype(np.float64)
    if PITCH_MODEL:
        enc_p = R.run(R.session(os.path.join(f, "linguistic-pitch.onnx")),
                      {"tokens": tokens, "languages": lang_ids, "ph_dur": ph_dur})[0]
        midi = R.run(R.session(os.path.join(f, "pitch.onnx")), {
            "encoder_out": enc_p, "ph_dur": ph_dur,
            "note_midi": np.array([group_midi], dtype=np.float32),
            "note_dur": word_frames[None, :],
            "pitch": step[None, :], "expr": np.full((1, n_frames), EXPR),
            "retake": np.ones((1, n_frames), dtype=bool),
            "spk_embed": np.broadcast_to(emb("dspitch"), (1, n_frames, EMB)),
            "steps": np.array(PITCH_STEPS)})[0].astype(np.float64)
    else:
        frame_group = np.repeat(group, ph_dur[0])
        midi = (R.smooth_pitch(step) + R.expression(frame_group, word_frames, seed))[None, :]
    f0 = R.midi_hz(midi)

    # 3. variance: breathiness, tension
    enc_v = R.run(R.session(os.path.join(f, "linguistic-variance.onnx")),
                  {"tokens": tokens, "languages": lang_ids, "ph_dur": ph_dur})[0]
    breath, tension = R.run(R.session(os.path.join(f, "variance.onnx")), {
        "encoder_out": enc_v, "ph_dur": ph_dur, "pitch": midi,
        "breathiness": np.zeros((1, n_frames)), "tension": np.zeros((1, n_frames)),
        "retake": np.ones((1, n_frames, 2), dtype=bool),
        "spk_embed": np.broadcast_to(emb("dsvariance"), (1, n_frames, EMB)),
        "steps": np.array(VARIANCE_STEPS)})[:2]

    # 4. acoustic
    mel = R.run(R.session(os.path.join(f, "acoustic.onnx")), {
        "tokens": tokens, "languages": lang_ids, "durations": ph_dur, "f0": f0,
        "tension": tension + TENSION_OFFSET, "breathiness": breath + BREATH_OFFSET,
        "gender": np.full((1, n_frames), GENDER), "velocity": np.full((1, n_frames), VELOCITY),
        "spk_embed": np.broadcast_to(emb("."), (1, n_frames, EMB)),
        "depth": np.array(DEPTH), "steps": np.array(ACOUSTIC_STEPS)})[0]

    if MEL_WARP != 1.0:
        mel = warp_mel(mel, MEL_WARP)

    # 5. vocoder
    voc = R.session(os.path.join(BANK, "dsvocoder", "chiaki_vocoder_2026.11.1.onnx"))
    wav = R.run(voc, {"mel": mel, "f0": f0 * VOC_F0})[0].reshape(-1).astype(np.float64)
    fade = int(R.FADE_S * R.SR)
    ramp = np.linspace(0.0, 1.0, fade)
    wav[:fade] *= ramp
    wav[-fade:] *= ramp[::-1]
    peak = float(np.max(np.abs(wav))) or 1.0
    return (wav / peak * 0.8 * 32767).astype(np.int16), names, n_frames


def warp_mel(mel, k):
    """Formant shift on the mel (dsconfig: 128 slaney bins, 40-21000 Hz): output bin at f takes the input at f / k."""
    import librosa
    hz = librosa.mel_frequencies(n_mels=mel.shape[-1], fmin=40, fmax=21000, htk=False)
    src = np.clip(hz / k, hz[0], hz[-1])
    m = mel.reshape(-1, mel.shape[-1])
    out = np.stack([np.interp(src, hz, row) for row in m])
    return out.reshape(mel.shape).astype(mel.dtype)


def install():
    """Point render_lem's render/render_best at this bank."""
    R.render = render
    R.best_octave = best_octave

"""Scratch: Hoshino Hanami ~AI<3dol~ v1.0 (DiffSinger) renderer, same interface as render_chiaki.

Bank: no variance model and no language ids; plain ARPAbet phones (aa, ax, hh...);
256-dim embeds; pitch model with note_rest; acoustic depth <= 0.6; AI<3dolGAN vocoder.
Speakers: Root (normal), Fragrance (power), Nectar (soft).
"""
import os
import sys

import numpy as np

sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
import render_chiaki as C  # noqa: E402

R = C.R
BANK = __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "hanami", "bank")
EMB = 256
SPEAKER = "Root"
EXPR = 1.0
PITCH_STEPS = 10
ACOUSTIC_STEPS = 20
DEPTH = 0.6
GENDER = 0.0
VELOCITY = 1.0
BEST_MIDI = (55, 79)
TARGET_MEDIAN = 67
_PHON = None


def phon():
    global _PHON
    if _PHON is None:
        _PHON = {p.strip(): i for i, p in enumerate(open(os.path.join(BANK, "dsmain", "phonemes.txt"), encoding="utf-8"))}
    return _PHON


def best_octave(midis):
    R.BEST_MIDI, R.TARGET_MEDIAN = BEST_MIDI, TARGET_MEDIAN
    return C._LEM_BEST_OCTAVE(midis)


def render(cache, text, notes, seed=0, cmu=None):
    phones = [p.split("/")[-1] for p in C.line_phones(text, cmu)]
    names, group = R.group_phones(["en/" + p if p not in ("hh", "cl") else p for p in phones], len(notes))
    names = [n.split("/")[-1] for n in names]
    n_tok = len(names)
    tokens = np.array([[phon()[n] for n in names]], dtype=np.int64)

    word_frames = R.to_frames([R.REST_S] + [d for _, d in notes])
    word_div = np.bincount(group, minlength=len(word_frames))
    group_midi = [notes[0][0]] + [m for m, _ in notes]
    ph_midi = np.array([[group_midi[g] for g in group]], dtype=np.int64)
    spk = lambda sub: np.fromfile(os.path.join(BANK, sub, SPEAKER + ".emb"), dtype=np.float32)  # noqa: E731

    # 1. durations
    enc, masks = R.run(R.session(os.path.join(BANK, "dsmain", "linguistic.onnx")),
                       {"tokens": tokens, "word_div": word_div[None, :], "word_dur": word_frames[None, :]})[:2]
    pred = R.run(R.session(os.path.join(BANK, "dsdur", "dur.onnx")),
                 {"encoder_out": enc, "x_masks": masks, "ph_midi": ph_midi,
                  "spk_embed": np.broadcast_to(spk("dsmain/embeds/variance"), (1, n_tok, EMB))})[0][0]
    ph_dur = R.fit_durations(pred, group, word_frames)[None, :]
    if C.MIN_CONS_FRAMES:
        ph_dur = C.min_consonants(ph_dur, names, group)
    n_frames = int(ph_dur.sum())

    # 2. pitch model (MIDI); the leading rest is a rest note
    step = np.repeat([group_midi[g] for g in group], ph_dur[0]).astype(np.float64)
    enc_p = R.run(R.session(os.path.join(BANK, "dspitch", "linguistic.onnx")),
                  {"tokens": tokens, "ph_dur": ph_dur})[0]
    midi = R.run(R.session(os.path.join(BANK, "dspitch", "pitch.onnx")), {
        "encoder_out": enc_p, "ph_dur": ph_dur,
        "note_midi": np.array([group_midi], dtype=np.float32),
        "note_rest": np.array([[True] + [False] * len(notes)]),
        "note_dur": word_frames[None, :],
        "pitch": step[None, :], "expr": np.full((1, n_frames), EXPR),
        "retake": np.ones((1, n_frames), dtype=bool),
        "spk_embed": np.broadcast_to(spk("dspitch/embeds"), (1, n_frames, EMB)),
        "steps": np.array(PITCH_STEPS)})[0].astype(np.float64)
    f0 = R.midi_hz(midi)

    # 3. acoustic
    mel = R.run(R.session(os.path.join(BANK, "dsmain", "acoustic.onnx")), {
        "tokens": tokens, "durations": ph_dur, "f0": f0,
        "gender": np.full((1, n_frames), GENDER), "velocity": np.full((1, n_frames), VELOCITY),
        "spk_embed": np.broadcast_to(spk("dsmain/embeds/acoustic"), (1, n_frames, EMB)),
        "depth": np.array(DEPTH), "steps": np.array(ACOUSTIC_STEPS)})[0]

    # 4. vocoder
    wav = R.run(R.session(os.path.join(BANK, "dsvocoder", "aidolgan.onnx")),
                {"mel": mel, "f0": f0})[0].reshape(-1).astype(np.float64)
    fade = int(R.FADE_S * R.SR)
    ramp = np.linspace(0.0, 1.0, fade)
    wav[:fade] *= ramp
    wav[-fade:] *= ramp[::-1]
    peak = float(np.max(np.abs(wav))) or 1.0
    return (wav / peak * 0.8 * 32767).astype(np.int16), names, n_frames


def install():
    R.render = render
    R.best_octave = best_octave

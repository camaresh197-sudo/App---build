#!/usr/bin/env python3
"""Headless renderer for the Lem DiffSinger DS 2.5 ONNX voicebank.

Pipeline: words -> ARPAbet (cmudict) -> en/ phonemes -> linguistic ->
variance (voicing, tension) -> acoustic (mel) -> PC-NSF-HiFiGAN (waveform).
Timing and pitch come from a note list; the duration predictor is off in the
bank's dsconfig.yaml, so each note's length is set here.

Needs the files that scripts/setup-render.sh puts in the cache:
  lem_v2_5/                          (Lem DS 2.5 bank)
  pc_nsf_hifigan_44.1k_hop512_128bin_2025.02.oudep   (vocoder, a zip)

Example:
  python3 tools/render_lem.py --out renders --text "hello" --notes "62:0.35,59:0.6" --seeds 0,1
"""
import argparse
import json
import os
import wave
import zipfile

import cmudict
import numpy as np
import onnxruntime as ort

SR = 44100
HOP = 512
FRAME_S = HOP / SR
CONS_S = 0.05      # seconds per consonant inside a note
REST_S = 0.25      # leading rest before the first syllable
SPEAKER = "Quoll"  # each model uses its own speaker embedding file
DEPTH = 0.6
STEPS = 20
VOC_NAME = "pc_nsf_hifigan_44.1k_hop512_128bin_2025.02"
EN_VOWELS = {"ah", "ax", "aa", "ae", "ao", "aw", "ay", "eh", "er", "ey", "ih", "iy", "ow", "oy", "uh", "uw", "oh"}


def cache_dir():
    return os.environ.get("HULA_RENDER_CACHE", os.path.join(os.path.expanduser("~"), ".cache", "hula-render"))


def session(path):
    return ort.InferenceSession(path, providers=["CPUExecutionProvider"])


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
        if base == "AH" and not stressed:
            sym = "ax"
        else:
            sym = base.lower()
        out.append("en/" + sym)
    return out


def line_to_phones(text, cmu):
    phones = []
    for word in text.lower().split():
        prons = cmu.get(word)
        if not prons:
            raise SystemExit(f"no pronunciation for {word!r}")
        phones.extend(arpa_to_en(prons[0]))
    return phones


def is_vowel(name):
    return name.split("/")[1] in EN_VOWELS


def group_notes(phones, n_notes):
    """Tokens with a leading SP rest, and the note each token belongs to.

    A note starts at its vowel and runs up to the next vowel, so consonants
    between two vowels belong to the earlier note.
    """
    names = ["SP"] + phones
    owner = [-1]
    note = -1
    for p in phones:
        if is_vowel(p):
            note += 1
        owner.append(max(note, 0))
    if note + 1 != n_notes:
        raise SystemExit(f"{note + 1} syllables but {n_notes} notes")
    return names, owner


def token_seconds(names, owner, notes):
    out = [0.0] * len(names)
    out[0] = REST_S
    for o, (_, total) in enumerate(notes):
        idxs = [i for i, x in enumerate(owner) if x == o and i > 0]
        vowel = [i for i in idxs if is_vowel(names[i])][0]
        vowel_s = max(total - CONS_S * (len(idxs) - 1), 0.05)
        for i in idxs:
            out[i] = vowel_s if i == vowel else CONS_S
    return out


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def cast(sess, name, arr):
    t = next(i for i in sess.get_inputs() if i.name == name).type
    if "float" in t:
        return arr.astype(np.float32)
    if "int64" in t:
        return arr.astype(np.int64)
    if "int32" in t:
        return arr.astype(np.int32)
    if "bool" in t:
        return arr.astype(np.bool_)
    return arr


def render(cache, text, notes, seed, cmu):
    bank = os.path.join(cache, "lem_v2_5")
    names, owner = group_notes(line_to_phones(text, cmu), len(notes))
    secs = token_seconds(names, owner, notes)

    phon = json.load(open(os.path.join(bank, "phonemes.json")))
    langs = json.load(open(os.path.join(bank, "languages.json")))
    tokens = np.array([[phon[n] for n in names]], dtype=np.int64)
    lang_ids = np.full((1, len(names)), langs["en"], dtype=np.int64)
    frames = [max(1, int(round(s / FRAME_S))) for s in secs]
    ph_dur = np.array([frames], dtype=np.int64)
    n_frames = int(ph_dur.sum())

    f0 = np.zeros(n_frames, dtype=np.float32)
    pos, last_hz = 0, midi_hz(notes[0][0])
    for i, n in enumerate(frames):
        o = owner[i]
        last_hz = midi_hz(notes[o][0]) if o >= 0 else last_hz
        f0[pos:pos + n] = last_hz
        pos += n
    f0 = f0[None, :]

    var = session(os.path.join(bank, "dsvariance", "pitch_variance_lem_25.variance.onnx"))
    lin = session(os.path.join(bank, "dsvariance", "linguistic.onnx"))
    aco = session(os.path.join(bank, "acoustic_lem_25.onnx"))
    voc = session(vocoder_path(cache))
    spk_var = np.fromfile(os.path.join(bank, "dsvariance", SPEAKER + ".emb"), dtype=np.float32)
    spk_aco = np.fromfile(os.path.join(bank, SPEAKER + ".emb"), dtype=np.float32)

    encoder_out = lin.run(None, {"tokens": tokens, "languages": lang_ids, "ph_dur": ph_dur})[0]
    var_in = {
        "encoder_out": encoder_out,
        "ph_dur": ph_dur,
        "pitch": f0,
        "voicing": np.zeros((1, n_frames), np.float32),
        "tension": np.zeros((1, n_frames), np.float32),
        "retake": np.ones((1, n_frames, 2), np.bool_),  # True = predict these frames
        "spk_embed": np.broadcast_to(spk_var, (1, n_frames, 256)).copy(),
        "steps": np.array(STEPS, np.int64),
    }
    voicing, tension = var.run(None, {k: cast(var, k, v) for k, v in var_in.items()})[:2]

    aco_in = {
        "tokens": tokens,
        "languages": lang_ids,
        "durations": ph_dur,
        "f0": f0,
        "voicing": voicing,
        "tension": tension,
        "gender": np.zeros((1, n_frames), np.float32),
        "velocity": np.ones((1, n_frames), np.float32),
        "spk_embed": np.broadcast_to(spk_aco, (1, n_frames, 256)).copy(),
        "depth": np.array(DEPTH, np.float32),
        "steps": np.array(STEPS, np.int64),
    }
    # Note: the diffusion noise comes from onnxruntime, not from --seeds, so the seed does not
    # control the output. Runs differ from one invocation to the next; each run is a new take.
    mel = aco.run(None, {k: cast(aco, k, v) for k, v in aco_in.items()})[0]

    wav = voc.run(None, {"mel": cast(voc, "mel", mel), "f0": cast(voc, "f0", f0)})[0].reshape(-1)
    peak = float(np.max(np.abs(wav))) or 1.0
    return (wav / peak * 0.8 * 32767).astype(np.int16), names, n_frames


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="output directory for WAV files")
    ap.add_argument("--text", required=True, help="words to sing, e.g. 'hello'")
    ap.add_argument("--notes", required=True, help="one midi:seconds pair per syllable, e.g. '62:0.35,59:0.6'")
    ap.add_argument("--seeds", default="0", help="comma-separated seeds (one WAV each)")
    ap.add_argument("--cache", default=cache_dir(), help="cache dir from setup-render.sh")
    args = ap.parse_args()

    notes = []
    for item in args.notes.split(","):
        m, d = item.split(":")
        notes.append((int(m), float(d)))
    cmu = cmudict.dict()
    os.makedirs(args.out, exist_ok=True)
    for s in [int(x) for x in args.seeds.split(",")]:
        pcm, names, n_frames = render(args.cache, args.text, notes, s, cmu)
        path = os.path.join(args.out, f"{args.text.replace(' ', '_')}_seed{s}.wav")
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        print(path, "phones", " ".join(names), "frames", n_frames, "seconds", round(len(pcm) / SR, 3))


if __name__ == "__main__":
    main()

"""Scratch headless renderer for the Lem DS 2.5 ONNX bank (not committed).

Pipeline: words -> ARPAbet (cmudict) -> en/ phonemes -> linguistic ->
variance (voicing, tension) -> acoustic (mel) -> PC-NSF-HiFiGAN (waveform).
Timing and pitch come from a fixed note list (duration predictor is off in
dsconfig.yaml). Usage: python3 render.py OUT_DIR "hello" "62:0.35,59:0.6" [seeds]
"""
import os
import sys
import site
import wave
import zipfile

sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import cmudict  # noqa: E402
import numpy as np  # noqa: E402
import onnxruntime as ort  # noqa: E402
import yaml  # noqa: E402

BANK = "/root/.cache/hula-render/lem_v2_5"
VOC_ZIP = "/root/.cache/hula-render/pc_nsf_hifigan_44.1k_hop512_128bin_2025.02.oudep"
VOC_DIR = __import__("os").path.join(__import__("os").environ.get("HULA_RENDER_CACHE", __import__("os").path.expanduser("~/.cache/hula-render")), "voc")
SR, HOP = 44100, 512
FRAME_S = HOP / SR
CONS_S = 0.05  # seconds per consonant inside a note (scratch choice)
SPEAKER = "Quoll"
DEPTH = 0.6
STEPS = 20

ARPA_VOWELS = {"AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW"}


def load_session(path):
    return ort.InferenceSession(path, providers=["CPUExecutionProvider"])


def ensure_vocoder():
    path = os.path.join(VOC_DIR, "pc_nsf_hifigan_44.1k_hop512_128bin_2025.02.onnx")
    if not os.path.exists(path):
        os.makedirs(VOC_DIR, exist_ok=True)
        zipfile.ZipFile(VOC_ZIP).extract(os.path.basename(path), VOC_DIR)
    return path


def arpa_to_en(word_phones):
    """ARPAbet phones of one word -> en/ symbols (stress stripped, unstressed AH -> ax)."""
    out = []
    for ph in word_phones:
        stressed = ph[-1] in "12"
        base = ph.rstrip("012")
        if base == "AH" and not stressed:
            sym = "ax"
        elif base == "ER" and not stressed:
            sym = "er"
        else:
            sym = base.lower()
        out.append("en/" + sym)
    return out


def line_to_phones(text):
    cmu = cmudict.dict()
    phones = []
    for word in text.lower().split():
        prons = cmu.get(word)
        if not prons:
            raise SystemExit(f"no pronunciation for {word!r}")
        phones.extend(arpa_to_en(prons[0]))
    return phones


EN_VOWELS = {"ah", "ax", "aa", "ae", "ao", "aw", "ay", "eh", "er", "ey", "ih", "iy", "ow", "oy", "uh", "uw", "oh"}


def is_vowel(name):
    return name != "SP" and name.split("/")[1] in EN_VOWELS


def group_notes(phones, note_list):
    """Token names with a leading SP rest, plus the note index each token belongs to.

    Consonants stay with the vowel before them (the previous note), per the bank rules.
    Consonants before the first vowel also join note 0 after the rest.
    """
    names = ["SP"] + phones
    owner = [-1]
    note = -1
    for p in phones:
        if is_vowel(p):
            note += 1
        owner.append(max(note, 0))
    if note + 1 != len(note_list):
        raise SystemExit(f"{note + 1} syllables but {len(note_list)} notes")
    return names, owner


def build_timeline(names, owner, note_list):
    """Seconds per token. Each note's duration is split: consonants CONS_S each, vowel takes the rest."""
    out = [0.0] * len(names)
    out[0] = 0.25
    for o in range(len(note_list)):
        idxs = [i for i, x in enumerate(owner) if x == o and i > 0]
        vowel = [i for i in idxs if is_vowel(names[i])][0]
        total = note_list[o][1]
        cons_n = len(idxs) - 1
        vowel_s = max(total - CONS_S * cons_n, 0.05)
        for i in idxs:
            out[i] = vowel_s if i == vowel else CONS_S
    return out


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def run(out_dir, text, notes_arg, seed):
    note_list = []
    for item in notes_arg.split(","):
        m, d = item.split(":")
        note_list.append((int(m), float(d)))
    phones = line_to_phones(text)
    names, owner = group_notes(phones, note_list)
    dur_s = build_timeline(names, owner, note_list)

    import json
    phon = json.load(open(os.path.join(BANK, "phonemes.json")))
    langs = json.load(open(os.path.join(BANK, "languages.json")))
    tokens = np.array([[phon[n] for n in names]], dtype=np.int64)
    lang_ids = np.array([[langs["en"]] * len(names)], dtype=np.int64)

    frames_per_tok = [max(1, int(round(d / FRAME_S))) for d in dur_s]
    ph_dur = np.array([frames_per_tok], dtype=np.int64)
    n_frames = int(ph_dur.sum())

    f0 = np.zeros(n_frames, dtype=np.float32)
    f = 0
    last_hz = midi_hz(note_list[0][0])
    tok_note = []
    for i, n in enumerate(frames_per_tok):
        o = owner[i]
        hz = midi_hz(note_list[o][0]) if o >= 0 else last_hz
        f0[f:f + n] = hz
        last_hz = hz
        f += n
    f0 = f0[None, :]

    ensure_vocoder()
    var = load_session(os.path.join(BANK, "dsvariance", "pitch_variance_lem_25.variance.onnx"))
    lin = load_session(os.path.join(BANK, "dsvariance", "linguistic.onnx"))
    aco = load_session(os.path.join(BANK, "acoustic_lem_25.onnx"))
    voc = load_session(os.path.join(VOC_DIR, "pc_nsf_hifigan_44.1k_hop512_128bin_2025.02.onnx"))

    spk_var = np.fromfile(os.path.join(BANK, "dsvariance", f"{SPEAKER}.emb"), dtype=np.float32)
    spk_aco = np.fromfile(os.path.join(BANK, f"{SPEAKER}.emb"), dtype=np.float32)

    def cast(sess, name, arr):
        t = [i for i in sess.get_inputs() if i.name == name][0].type
        return arr.astype(np.float32 if "float" in t else np.int64 if "int64" in t else np.int32 if "int32" in t else np.bool_ if "bool" in t else arr.dtype)

    enc = lin.run(None, {"tokens": tokens, "languages": lang_ids, "ph_dur": ph_dur})
    encoder_out, x_masks = enc[0], enc[1]
    var_in = {
        "encoder_out": encoder_out,
        "ph_dur": ph_dur,
        "pitch": f0,
        "voicing": np.zeros((1, n_frames), np.float32),
        "tension": np.zeros((1, n_frames), np.float32),
        "retake": np.ones((1, n_frames, 2), np.bool_),
        "spk_embed": np.broadcast_to(spk_var, (1, n_frames, 256)).astype(np.float32).copy(),
        "steps": np.array(STEPS, np.int64),
    }
    var_in = {k: cast(var, k, v) for k, v in var_in.items()}
    v_out = var.run(None, var_in)
    voicing_pred, tension_pred = v_out[0], v_out[1]

    aco_in = {
        "tokens": tokens,
        "languages": lang_ids,
        "durations": ph_dur,
        "f0": f0,
        "voicing": voicing_pred,
        "tension": tension_pred,
        "gender": np.zeros((1, n_frames), np.float32),
        "velocity": np.ones((1, n_frames), np.float32),
        "spk_embed": np.broadcast_to(spk_aco, (1, n_frames, 256)).astype(np.float32).copy(),
        "depth": np.array(DEPTH, np.float32),
        "steps": np.array(STEPS, np.int64),
    }
    aco_in = {k: cast(aco, k, v) for k, v in aco_in.items()}
    np.random.seed(seed)
    mel = aco.run(None, aco_in)[0]

    voc_in = {"mel": mel.astype(np.float32), "f0": f0.astype(np.float32)}
    voc_in = {k: cast(voc, k, v) for k, v in voc_in.items()}
    wav = voc.run(None, voc_in)[0].reshape(-1)
    peak = float(np.max(np.abs(wav))) or 1.0
    pcm = (wav / peak * 0.8 * 32767).astype(np.int16)

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{text.replace(' ', '_')}_seed{seed}.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(path, "frames", n_frames, "mel", mel.shape, "wav_s", round(len(pcm) / SR, 3), "phones", names)
    return path


if __name__ == "__main__":
    out_dir, text, notes = sys.argv[1], sys.argv[2], sys.argv[3]
    seeds = [int(s) for s in sys.argv[4].split(",")] if len(sys.argv) > 4 else [0]
    for s in seeds:
        run(out_dir, text, notes, s)

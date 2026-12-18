"""Build SoulX-Singer prompt + target metadata for Jeff's sung lines (pillar level).

Reference: an existing SoulX output clip (godot/hula/audio/vox/C4.ogg, shipped m9 victory line) so the
timbre is the same model output as Jeff's established sung voice (the VocalSet m9 reference WAV was not
available offline). Prompt f0 is measured from that clip (pyin, 50 fps).

Usage: python soulx_meta.py OUT_DIR
Writes OUT_DIR/prompt.wav, prompt.json, targets/<id>.json, targets/index.json
"""
import json, os, re, sys
import numpy as np, librosa, soundfile as sf, cmudict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
VOX = os.path.join(ROOT, "godot", "hula", "audio", "vox")
SR, HOP = 24000, 480
REF_CLIP = "C4"
REF_WORDS = ["i", "won't", "eat", "a", "vinegar", "sandwich"]
REF_ONSETS = [0.0, 0.42, 0.84, 1.26, 1.68, 2.10]

CMU = cmudict.dict()
CMU.setdefault("im", [["AY1", "M"]])
CMU.setdefault("gayness", [["G", "EY1", "N", "AH0", "S"]])
CMU.setdefault("redline", [["R", "EH1", "D", "L", "AY2", "N"]])
CMU["letting"] = [["L", "EH1", "T", "IH0", "NG"]]
# revision 5 lyric: intro_s5_b "... I'm a fucking show!" (explicit entry so the word never falls back to OOV)
CMU["fucking"] = [["F", "AH1", "K", "IH0", "NG"]]


def phon(w):
    w = w.lower().replace("'", "")
    pr = CMU.get(w)
    return "en_" + "-".join(pr[0])


# ---- target lines: (id, words with (word, dur_s, MIDI pitch))
TARGETS = {
    "intro_jeff_0": [("gayness", .24, 64), ("is", .12, 64), ("the", .10, 66), ("best", .26, 68), ("trait", .28, 69),
                     ("of", .10, 66), ("all", .56, 64)],
    "intro_s5_a": [("jeff", .20, 64), ("is", .14, 64), ("gay", .24, 66), ("so", .15, 66), ("gay", .26, 68),
                   ("im", .16, 69), ("the", .10, 68), ("king", .24, 68), ("of", .12, 66), ("the", .11, 66),
                   ("show", .62, 64)],
    # rev 5: user lyric "Gayness trumps all, I'm a fucking show!" (was "... and I'm not letting go!")
    "intro_s5_b": [("gayness", .28, 64), ("trumps", .22, 66), ("all", .30, 68), ("im", .18, 68),
                   ("a", .12, 66), ("fucking", .42, 64), ("show", .72, 64)],
    "duet_1_jeff": [("jeff", .20, 64), ("is", .15, 64), ("gay", .24, 68), ("so", .15, 66), ("gay", .25, 68),
                    ("come", .19, 66), ("and", .14, 64), ("play", .40, 64)],
    "duet_2_jeff": [("whose", .22, 64), ("gayness", .29, 68), ("trumps", .21, 66), ("all", .31, 68),
                    ("say", .19, 66), ("my", .15, 64), ("name", .44, 68)],
    "duet_3_jeff": [("sing", .23, 64), ("with", .15, 64), ("me", .25, 68), ("tin", .18, 69), ("can", .16, 68),
                    ("gay", .24, 66), ("and", .15, 68), ("proud", .42, 64)],
    "duet_4_jeff": [("gayness", .26, 64), ("trumps", .21, 66), ("all", .31, 68), ("now", .16, 68),
                    ("take", .18, 66), ("your", .14, 64), ("best", .17, 66), ("shot", .38, 64)],
}
LEAD, GAP = 0.12, 0.12


def build_prompt(out):
    y, _ = librosa.load(os.path.join(VOX, REF_CLIP + ".ogg"), sr=SR)
    n = len(y)
    f0, vf, _ = librosa.pyin(y, fmin=70, fmax=550, sr=SR, frame_length=1920, hop_length=HOP)
    f0 = np.where(vf, f0, 0.0)
    nfr = len(f0)
    t = np.arange(nfr) * HOP / SR
    # word boundaries on the clip; last word runs to the active end
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=240))
    e = S.sum(0)
    act = np.nonzero(e > e.max() * 0.04)[0]
    end = act[-1] * 240 / SR + 0.05
    start = max(0.0, act[0] * 240 / SR - 0.02)
    edges = [start] + [o + 0.15 + 0.02 for o in REF_ONSETS[1:]] + [min(end, n / SR)]
    # snap word starts to the f0 gap nearest each onset? keep grid; pitch = median of voiced frames in word
    dur, text, ph, pitch, ntype = [], [], [], [], []
    pos = 0.0
    for w, a, b in zip(REF_WORDS, edges[:-1], edges[1:]):
        if a - pos > 0.02:
            dur.append(a - pos); text.append("<SP>"); ph.append("<SP>"); pitch.append(0); ntype.append(1)
        m = f0[(t >= a) & (t < b) & (f0 > 0)]
        mid = int(round(69 + 12 * np.log2(np.median(m) / 440))) if m.size else 64
        dur.append(b - a); text.append(w); ph.append(phon(w)); pitch.append(mid); ntype.append(2)
        pos = b
    dur.append(n / SR - pos); text.append("<SP>"); ph.append("<SP>"); pitch.append(0); ntype.append(1)
    meta = [{"index": "ref_" + REF_CLIP, "language": "English", "time": [0, int(round(n / SR * 1000))],
             "duration": " ".join(f"{d:.3f}" for d in dur), "text": " ".join(text), "phoneme": " ".join(ph),
             "note_pitch": " ".join(map(str, pitch)), "note_type": " ".join(map(str, ntype)),
             "f0": " ".join(f"{x:.1f}" for x in f0)}]
    y24 = librosa.resample(y, orig_sr=SR, target_sr=SR)
    sf.write(os.path.join(out, "prompt.wav"), y24.astype(np.float32), SR)
    json.dump(meta, open(os.path.join(out, "prompt.json"), "w"))
    return meta


def build_target(name, words):
    dur, text, ph, pitch, ntype = [LEAD], ["<SP>"], ["<SP>"], [0], [1]
    for w, d, m in words:
        dur.append(d); text.append(w); ph.append(phon(w)); pitch.append(int(m)); ntype.append(2)
    dur.append(GAP); text.append("<SP>"); ph.append("<SP>"); pitch.append(0); ntype.append(1)
    total = sum(dur)
    # SoulX: "im" etc. in text is fine; f0 empty for targets
    return {"index": name, "language": "English", "time": [0, int(round(total * 1000))],
            "duration": " ".join(f"{d:.3f}" for d in dur), "text": " ".join(text), "phoneme": " ".join(ph),
            "note_pitch": " ".join(map(str, pitch)), "note_type": " ".join(map(str, ntype)), "f0": ""}


if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); os.makedirs(os.path.join(out, "targets"), exist_ok=True)
    build_prompt(out)
    idx = {}
    for name, words in TARGETS.items():
        meta = [build_target(name, words)]
        json.dump(meta, open(os.path.join(out, "targets", name + ".json"), "w"))
        idx[name] = sum(float(x) for x in meta[0]["duration"].split())
        print(name, "len", round(idx[name], 2), "words", len(words))
    json.dump(idx, open(os.path.join(out, "targets", "index.json"), "w"), indent=1)

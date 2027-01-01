#!/usr/bin/env python3
"""SoulX-Singer prompt + target for Jeff's beam line "I am Jeff!".

Voice reference: VocalSet male9 `row_straight` (the same m9 timbre as Jeff's established SoulX
victory lines, alignment tools/scratch/soulx/m9_row_straight_align.json). One shouted line.

Run with the system Python (numpy/librosa/soundfile):
    python tools/jake_fight/soulx_meta_jeff.py WORK_DIR
Writes WORK_DIR/{prompt.wav,prompt.json,targets/jeff_v_iamjeff.json,index.json}.
Then render with tools/pillar_audio/soulx_run.py in the SoulX venv (see build_jeff_voice.py).
"""
import json
import os
import sys

import librosa
import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SR, HOP = 24000, 480
REF = os.environ.get("SOULX_REF_M9") or r"E:\hula-render\soulx\cand\m9_row_straight.wav"
ALIGN = os.path.join(REPO, "tools", "scratch", "soulx", "m9_row_straight_align.json")
LEAD, TAIL = 0.12, 0.22

# Reference words (CMU pronunciations) for the VocalSet "Row, row, row your boat" excerpt.
REF_PHONES = {
    "row": "R OW1", "your": "Y UH1 R", "boat": "B OW1 T", "gently": "JH EH1 N T L IY0",
    "down": "D AW1 N", "the": "DH AH0", "stream": "S T R IY1 M",
}
REF_SYL = {"row": 1, "your": 1, "boat": 1, "gently": 2, "down": 1, "the": 1, "stream": 1}

# (text, [(syllable, seconds, MIDI pitch, ARPAbet phones)]) - m9 sits around MIDI 64.
LINES = {
    "jeff_v_iamjeff": ("I am Jeff!", [
        ("I", .20, 66, "AY1"), ("am", .12, 65, "AE1-M"), ("jeff", .46, 66, "JH-EH1-F"),
    ]),
    # the back air (user's words): a sing-song "oops", then the confession
    "jeff_v_oops": ("Oops, I shit myself", [
        ("oops", .46, 69, "UW1-P-S"), ("", .18, 0, ""), ("I", .24, 65, "AY1"), ("shit", .36, 67, "SH-IH1-T"), ("my", .26, 65, "M-AY1"), ("self", .52, 63, "S-EH1-L-F"),
    ]),
    # neutral B at full charge (user's words)
    "jeff_v_max": ("Gayness to the max", [
        ("gay", .34, 67, "G-EY1"), ("ness", .24, 65, "N-AH0-S"), ("to", .18, 64, "T-UW1"), ("the", .16, 64, "DH-AH0"), ("max", .66, 70, "M-AE1-K-S"),
    ]),
}
ORDER = list(LINES)


def phon(w):
    return "en_" + "-".join(REF_PHONES[w].split())


def build_prompt(out):
    ws = [tuple(x) for x in json.load(open(ALIGN))]
    y, _ = librosa.load(REF, sr=SR)
    cut = ws[-1][2] + 0.10
    y = y[: int(cut * SR)]
    f0, vf, _ = librosa.pyin(y, fmin=60, fmax=600, sr=SR, frame_length=1920, hop_length=HOP)
    f0 = np.where(vf, f0, 0.0)
    t = np.arange(len(f0)) * HOP / SR
    r = []
    pos = 0.0
    for w, a, b in ws:
        if a - pos > .05:
            r.append((a - pos, "<SP>", "<SP>", 0, 1))
        else:
            a = pos
        n = REF_SYL[w]
        edges = np.linspace(a, b, n + 1)
        for k in range(n):
            m = f0[(t >= edges[k]) & (t < edges[k + 1]) & (f0 > 0)]
            mid = int(round(69 + 12 * np.log2(np.median(m) / 440))) if m.size else 58
            r.append((edges[k + 1] - edges[k], w, phon(w), mid, 2 if k == 0 else 3))
        pos = b
    r.append((len(y) / SR - pos, "<SP>", "<SP>", 0, 1))
    J = lambda i, f=str: " ".join(f(q[i]) for q in r)
    meta = [{"index": "vocalset_m9", "language": "English", "time": [0, int(round(len(y) / SR * 1000))],
             "duration": J(0, lambda d: f"{d:.3f}"), "text": J(1), "phoneme": J(2),
             "note_pitch": J(3), "note_type": J(4), "f0": " ".join(f"{x:.1f}" for x in f0)}]
    sf.write(os.path.join(out, "prompt.wav"), y.astype(np.float32), SR)
    json.dump(meta, open(os.path.join(out, "prompt.json"), "w"), ensure_ascii=False)
    print("reference %.2fs, %d notes, f0 %s" % (len(y) / SR, sum(1 for q in r if q[4] != 1), J(3)))


def build_target(name, entries):
    dur, text, ph, pitch, ntype = [LEAD], ["<SP>"], ["<SP>"], [0], [1]
    for syll, d, m, phones in entries:
        dur.append(d)
        if m == 0:
            text.append("<SP>"); ph.append("<SP>"); pitch.append(0); ntype.append(1)
        else:
            text.append(syll); ph.append("en_" + phones); pitch.append(int(m)); ntype.append(2)
    dur.append(TAIL); text.append("<SP>"); ph.append("<SP>"); pitch.append(0); ntype.append(1)
    total = sum(dur)
    return {"index": name, "language": "English", "time": [0, int(round(total * 1000))],
            "duration": " ".join(f"{d:.3f}" for d in dur), "text": " ".join(text), "phoneme": " ".join(ph),
            "note_pitch": " ".join(map(str, pitch)), "note_type": " ".join(map(str, ntype)), "f0": ""}


if __name__ == "__main__":
    work = os.path.abspath(sys.argv[1])
    os.makedirs(os.path.join(work, "targets"), exist_ok=True)
    build_prompt(work)
    idx = {}
    for n in ORDER:
        text, entries = LINES[n]
        m = [build_target(n, entries)]
        json.dump(m, open(os.path.join(work, "targets", n + ".json"), "w"), ensure_ascii=False)
        idx[n] = round(sum(float(x) for x in m[0]["duration"].split()), 3)
    json.dump(idx, open(os.path.join(work, "index.json"), "w"), indent=1)
    print("targets", len(idx), "total s", round(sum(idx.values()), 1))
    print(" ".join("%s=%.2f" % kv for kv in idx.items()))

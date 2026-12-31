#!/usr/bin/env python3
"""SoulX-Singer prompt + targets for Trashy Mama's side-B voice (Cry for Ice Cream).

Voice reference: VocalSet female7 `row_straight` (CC BY 4.0) - a bright, full female
voice, deliberately not any of the male references used for Jeff (m9) or the vaquero
(m3), so Mama has her own voice. Override with SOULX_REF_F.

Lines: she sobs while demanding ice cream (3 takes), then yells "Wrong flavor, bitch!"
when the cone is handed over.

Run with the system Python (numpy/librosa/soundfile):
    python tools/jake_fight/soulx_meta_mama.py WORK_DIR
Writes WORK_DIR/{prompt.wav,prompt.json,targets/*.json,index.json}.
Then render with tools/pillar_audio/soulx_run.py in the SoulX venv (see build_mama_voice.py).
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
REF_NAME = "f7_row_straight"
REF = os.environ.get("SOULX_REF_F") or os.path.join(r"E:\hula-render\soulx\cand", REF_NAME + ".wav")
ALIGN = os.path.join(REPO, "tools", "scratch", "soulx", REF_NAME + "_align.json")
LEAD, TAIL = 0.10, 0.18

# Reference words (CMU pronunciations) for the VocalSet "Row, row, row your boat" excerpt.
REF_PHONES = {
    "row": "R OW1", "your": "Y UH1 R", "boat": "B OW1 T", "gently": "JH EH1 N T L IY0",
    "down": "D AW1 N", "the": "DH AH0", "stream": "S T R IY1 M",
}
REF_SYL = {"row": 1, "your": 1, "boat": 1, "gently": 2, "down": 1, "the": 1, "stream": 1}

# Each line: (text, [(syllable, seconds, MIDI pitch or 0 for rest, ARPAbet phones)])
# Crying: sobs are short falling notes (high -> low), the demand rises up to "ice cream".
LINES = {
    "mama_cry": ("Boo hoo! Waaah! I want ice cream!", [
        ("boo", .22, 70, "B-UW1"), ("hoo", .32, 66, "HH-UW1"), ("_", .08, 0, ""),
        ("wa", .20, 73, "W-AA1"), ("aah", .42, 68, "AA1"), ("_", .10, 0, ""),
        ("I", .15, 69, "AY1"), ("want", .20, 67, "W-AA1-N-T"), ("_", .05, 0, ""),
        ("ice", .26, 74, "AY1-S"), ("cream", .46, 71, "K-R-IY1-M"),
    ]),
    "mama_cry_2": ("Waaah! Boo hoo hoo! Gimme ice cream! Waaah!", [
        ("wa", .18, 74, "W-AA1"), ("aah", .36, 69, "AA1"), ("_", .07, 0, ""),
        ("boo", .16, 69, "B-UW1"), ("hoo", .17, 67, "HH-UW1"), ("_", .05, 0, ""), ("hoo", .24, 64, "HH-UW1"),
        ("_", .08, 0, ""),
        ("gim", .15, 70, "G-IH1"), ("me", .17, 69, "M-IY1"),
        ("ice", .24, 75, "AY1-S"), ("cream", .44, 72, "K-R-IY1-M"), ("_", .07, 0, ""),
        ("aah", .34, 67, "AA1"),
    ]),
    "mama_cry_3": ("Boo hoo hoo! I want ice cream! Waaah!", [
        ("boo", .18, 70, "B-UW1"), ("hoo", .18, 68, "HH-UW1"), ("_", .05, 0, ""), ("hoo", .26, 65, "HH-UW1"),
        ("_", .08, 0, ""),
        ("I", .14, 69, "AY1"), ("want", .19, 67, "W-AA1-N-T"), ("_", .05, 0, ""),
        ("ice", .25, 74, "AY1-S"), ("cream", .44, 71, "K-R-IY1-M"), ("_", .08, 0, ""),
        ("wa", .20, 72, "W-AA1"), ("aah", .38, 67, "AA1"),
    ]),
    "mama_yell": ("Wrong flavor, bitch!", [
        ("wrong", .30, 66, "R-AO1-NG"),
        ("fla", .19, 68, "F-L-EY1"), ("vor", .25, 63, "V-ER0"),
        ("_", .10, 0, ""),
        ("bitch", .55, 61, "B-IH1-CH"),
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
    f0, vf, _ = librosa.pyin(y, fmin=110, fmax=800, sr=SR, frame_length=1920, hop_length=HOP)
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
            mid = int(round(69 + 12 * np.log2(np.median(m) / 440))) if m.size else 60
            r.append((edges[k + 1] - edges[k], w, phon(w), mid, 2 if k == 0 else 3))
        pos = b
    r.append((len(y) / SR - pos, "<SP>", "<SP>", 0, 1))
    J = lambda i, f=str: " ".join(f(q[i]) for q in r)
    meta = [{"index": "vocalset_" + REF_NAME, "language": "English", "time": [0, int(round(len(y) / SR * 1000))],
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

#!/usr/bin/env python3
"""SoulX-Singer prompt + targets for AUTORI SMASH (El Charro), the vaquero.

Voice reference: VocalSet male3 `row_straight` (CC BY 4.0) - a dark, chesty
baritone (median f0 ~160 Hz), deliberately NOT the m9 reference used for
Jeff/vaquero in the chili song, nor m4/m6 from that song. His own voice.

Spanish lines are phonemised into ARPAbet by hand (SoulX-Singer's phoneme set is
English); each syllable is its own SoulX note with a duration and a MIDI pitch
around D3 (50), like a gruff vaquero shout rather than a melody.

Run with the system Python (numpy/librosa/soundfile/cmudict):
    python tools/jake_fight/soulx_meta_autori.py WORK_DIR
Writes WORK_DIR/{prompt.wav,prompt.json,targets/*.json,index.json}.
Then render with tools/pillar_audio/soulx_run.py in the SoulX venv (see build_autori_audio.py --soulx).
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
REF = os.environ.get("SOULX_REF") or os.path.join(os.path.expanduser("~"), ".cache", "hula-render", "soulx", "ref", "m3_row_straight.wav")
ALIGN = os.path.join(REPO, "tools", "scratch", "soulx", "m3_row_straight_align.json")
LEAD, TAIL = 0.12, 0.22

# Reference words (CMU pronunciations) for the VocalSet "Row, row, row your boat" excerpt.
REF_PHONES = {
    "row": "R OW1", "your": "Y UH1 R", "boat": "B OW1 T", "gently": "JH EH1 N T L IY0",
    "down": "D AW1 N", "the": "DH AH0", "stream": "S T R IY1 M",
}
REF_SYL = {"row": 1, "your": 1, "boat": 1, "gently": 2, "down": 1, "the": 1, "stream": 1}

# ------------------------------------------------------------------ targets
# Each line: (text, [(syllable, seconds, MIDI pitch or 0 for rest, ARPAbet phones)])
# Spanish -> ARPAbet: a=AA e=EH i=IY o=OW u=UW; j/ge/gi=HH; n~=N-Y; ll/y=Y; rr=R;
# c(e/i)/z=S; qu/gu=K/G + silent u; diphthongs ay=AY, ey=EY, oy=OY, uy=UW-IY.
# Pitch stays in the m3 baritone's chest range (A2-G3 = MIDI 45-55) with a
# few shouts up to 58; stress is carried by duration + a step up, not a tune.
LINES = {
    "autori_v_taunt": ("\u00a1Ol\u00e9, ol\u00e9 y ol\u00e9!", [
        ("o", .22, 50, "OW0"), ("le", .44, 56, "L-EH1"), ("_", .12, 0, ""),
        ("o", .20, 51, "OW0"), ("le", .42, 56, "L-EH1"), ("_", .10, 0, ""),
        ("y", .14, 52, "IY1"), ("_", .05, 0, ""),
        ("o", .22, 51, "OW0"), ("le", .70, 58, "L-EH1"),
    ]),
    "autori_v_taunt_2": ("\u00a1\u00c1ndale, vaquero! \u00bfEso es todo?", [
        ("an", .20, 52, "AA1-N"), ("da", .12, 53, "D-AA0"), ("le", .22, 51, "L-EH0"), ("_", .10, 0, ""),
        ("va", .18, 53, "B-AA1"), ("que", .13, 52, "K-EH0"), ("ro", .30, 49, "R-OW0"), ("_", .16, 0, ""),
        ("e", .15, 51, "EH1"), ("so", .21, 50, "S-OW0"), ("_", .10, 0, ""),
        ("es", .20, 48, "EH1-S"), ("_", .06, 0, ""),
        ("to", .18, 51, "T-OW1"), ("do", .46, 45, "D-OW0"),
    ]),
    "autori_v_taunt_3": ("\u00a1Ay, ay, ay! \u00a1Viva el charro!", [
        ("ay", .34, 54, "AY1"), ("_", .10, 0, ""),
        ("ay", .34, 56, "AY1"), ("_", .10, 0, ""),
        ("ay", .38, 57, "AY1"), ("_", .20, 0, ""),
        ("vi", .17, 53, "B-IY1"), ("va", .30, 54, "B-AA0"), ("_", .08, 0, ""),
        ("el", .14, 52, "EH1-L"), ("_", .06, 0, ""),
        ("cha", .20, 54, "CH-AA1"), ("rro", .58, 50, "R-OW0"),
    ]),
    "autori_v_ole": ("\u00a1Ol\u00e9!", [
        ("o", .20, 51, "OW0"), ("le", .62, 58, "L-EH1"),
    ]),
    "autori_v_besito": ("\u00a1Un besito!", [
        ("un", .17, 52, "UW1-N"), ("be", .15, 54, "B-EH1"), ("si", .13, 54, "S-IY0"), ("to", .34, 50, "T-OW0"),
    ]),
    "autori_v_arriba": ("\u00a1Arriba!", [
        ("a", .18, 52, "AA1"), ("rri", .14, 54, "R-IY1"), ("ba", .52, 56, "B-AA0"),
    ]),
    "autori_v_ijole": ("\u00a1H\u00edjole!", [
        ("ji", .22, 53, "HH-IY1"), ("jo", .16, 52, "HH-OW0"), ("le", .46, 48, "L-EH0"),
    ]),
    "autori_v_upa": ("\u00a1\u00dapa!", [
        ("u", .22, 55, "UW1"), ("pa", .38, 58, "P-AA0"),
    ]),
    "autori_v_aguas": ("\u00a1Aguas!", [
        ("a", .20, 53, "AA1"), ("guas", .48, 56, "G-W-AA0-S"),
    ]),
    "autori_v_ay": ("\u00a1Ay!", [
        ("ay", .38, 55, "AY1"),
    ]),
    "autori_v_ay_2": ("\u00a1Uy!", [
        ("uy", .36, 55, "UW1-IY0"),
    ]),
    "autori_v_ay_3": ("\u00a1Ay, ay, ay!", [
        ("ay", .28, 54, "AY1"), ("_", .06, 0, ""), ("ay", .28, 55, "AY1"), ("_", .06, 0, ""), ("ay", .42, 57, "AY1"),
    ]),
    "autori_v_ko": ("\u00a1Aaaaay!", [
        ("a", .30, 57, "AA1"), ("a", .26, 56, "AA1"), ("a", .24, 54, "AA1"), ("y", .55, 48, "AY1"),
    ]),
    "autori_v_win": ("\u00a1Viva! \u00a1Soy el rey del rodeo!", [
        ("vi", .18, 54, "B-IY1"), ("va", .32, 56, "B-AA0"), ("_", .16, 0, ""),
        ("soy", .30, 55, "S-OY1"), ("_", .08, 0, ""),
        ("el", .13, 53, "EH1-L"), ("_", .06, 0, ""),
        ("rey", .32, 57, "R-EY1"), ("_", .08, 0, ""),
        ("del", .13, 52, "D-EH1-L"), ("_", .06, 0, ""),
        ("ro", .17, 55, "R-OW1"), ("de", .13, 54, "D-EH0"), ("o", .62, 52, "OW0"),
    ]),
    "autori_v_lose": ("Ay... me ganaste, compadre.", [
        ("ay", .60, 45, "AY1"), ("_", .20, 0, ""),
        ("me", .20, 47, "M-EH0"), ("_", .06, 0, ""),
        ("ga", .17, 49, "G-AA1"), ("nas", .17, 48, "N-AA1-S"), ("te", .22, 46, "T-EH0"), ("_", .18, 0, ""),
        ("com", .24, 47, "K-OW1-M"), ("pa", .17, 46, "P-AA1"), ("dre", .66, 43, "D-R-EH0"),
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
            mid = int(round(69 + 12 * np.log2(np.median(m) / 440))) if m.size else 50
            r.append((edges[k + 1] - edges[k], w, phon(w), mid, 2 if k == 0 else 3))
        pos = b
    r.append((len(y) / SR - pos, "<SP>", "<SP>", 0, 1))
    J = lambda i, f=str: " ".join(f(q[i]) for q in r)
    meta = [{"index": "vocalset_m3", "language": "English", "time": [0, int(round(len(y) / SR * 1000))],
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

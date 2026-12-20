"""SoulX-Singer targets, revision 6 (pace audit margin): re-render taunt_9 and taunt_10 a touch slower so their
ACTIVE speech pace sits clearly at/below taunt_8's (independent auditor: taunt_9 active 10w/12syl needs >=1.95 s,
taunt_10 9w/11syl needs >=2.0 s, target ~-2% margin). Same texts as rev 4 (soulx_meta4): word durations +7% / +19%.
Writes WORK/soulx6/{prompt.*, targets/*.json, index.json}; assemble.py --soulx6 installs them over soulx4 with no stretch.
Usage: python soulx_meta6.py WORK_DIR
"""
import json, os, shutil, sys
import cmudict

CMU = cmudict.dict()
for w, ph in {"im": [["AY1", "M"]], "jeffs": [["JH", "EH1", "F", "S"]], "youre": [["Y", "UH1", "R"]],
              "grandmas": [["G", "R", "AE1", "N", "D", "M", "AA2", "Z"]],
              "gayest": [["G", "EY1", "IH0", "S", "T"]]}.items():
    CMU.setdefault(w, ph)
LEAD, GAP = 0.12, 0.12


def phon(w):
    return "en_" + "-".join(CMU[w.lower()][0])


def W(*rows):
    return [(w, round(d, 3), m) for w, d, m in rows]


TARGETS = {
    # 10 words, 2.15 -> 2.39 s (rev 4 was 2.00 -> 2.24 s; installed active was 1.92 s)
    "taunt_9": W(("you", .15, 64), ("call", .20, 66), ("that", .13, 64), ("a", .09, 64), ("punch", .24, 68),
                 ("my", .12, 64), ("grandmas", .26, 66), ("ass", .22, 66), ("hits", .16, 64), ("harder", .58, 64)),
    # 9 words, 2.15 -> 2.39 s (rev 4 was 1.80 -> 2.04 s; installed active was 1.74 s)
    "taunt_10": W(("gayest", .28, 68), ("thing", .18, 66), ("on", .10, 64), ("this", .13, 64), ("tower", .28, 66),
                  ("youre", .16, 66), ("a", .08, 64), ("tin", .16, 64), ("dick", .78, 64)),
}
ORDER = ["taunt_9", "taunt_10"]


def build_target(name, words):
    dur, text, ph, pitch, ntype = [LEAD], ["<SP>"], ["<SP>"], [0], [1]
    for w, d, m in words:
        dur.append(d); text.append(w); ph.append(phon(w)); pitch.append(int(m)); ntype.append(2)
    dur.append(GAP); text.append("<SP>"); ph.append("<SP>"); pitch.append(0); ntype.append(1)
    return {"index": name, "language": "English", "time": [0, int(round(sum(dur) * 1000))],
            "duration": " ".join(f"{d:.3f}" for d in dur), "text": " ".join(text), "phoneme": " ".join(ph),
            "note_pitch": " ".join(map(str, pitch)), "note_type": " ".join(map(str, ntype)), "f0": ""}


if __name__ == "__main__":
    work = os.path.abspath(sys.argv[1])
    src = os.path.join(work, "soulx3"); out = os.path.join(work, "soulx6")
    os.makedirs(os.path.join(out, "targets"), exist_ok=True)
    shutil.copy(os.path.join(src, "prompt.wav"), os.path.join(out, "prompt.wav"))
    shutil.copy(os.path.join(src, "prompt.json"), os.path.join(out, "prompt.json"))
    idx = {}
    for name in ORDER:
        m = [build_target(name, TARGETS[name])]
        json.dump(m, open(os.path.join(out, "targets", name + ".json"), "w"), ensure_ascii=False)
        idx[name] = round(sum(float(x) for x in m[0]["duration"].split()), 3)
    json.dump(idx, open(os.path.join(out, "index.json"), "w"), indent=1)
    print("targets", len(idx), "total s", round(sum(idx.values()), 1))
    print(" ".join("%s=%.2f" % kv for kv in idx.items()))

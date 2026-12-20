"""SoulX-Singer targets, revision 7 (intelligibility tweak, candidates only): slower/clearer variants of
  a1_v5  (Act 1): "I'm not dead mother fucker. I'm gayest of all!"  (longer "gayest of all")
  ts3_2  (S3):   "Eat my giant robot ass!"                            (slower words, shorter held "ass")
  ts3_3  (S3):   "Climb tin can — I'll shit from the top!"            (slower first phrase)
Rendered to WORK/soulx7/out; the better take per line (by faster-whisper + pace) is copied over WORK/soulx5/out.
Writes WORK/soulx7/{prompt.*, targets/*.json, index.json}. Usage: python soulx_meta7.py WORK_DIR
"""
import json, os, shutil, sys
import cmudict

CMU = cmudict.dict()
for w, ph in {"im": [["AY1", "M"]], "gayest": [["G", "EY1", "IH0", "S", "T"]], "robot": [["R", "OW1", "B", "AA2", "T"]]}.items():
    CMU.setdefault(w, ph)
LEAD, GAP = 0.12, 0.12


def phon(w):
    return "en_" + "-".join(CMU[w.lower()][0])


def W(*rows):
    return [(w, round(d, 3), m) for w, d, m in rows]


TARGETS = {
    # 9 words; 4.04 s raw (was 3.64); "gayest .54 / of .22 / all .92"
    "a1_v5": W(("im", .30, 64), ("not", .22, 64), ("dead", .34, 66), ("mother", .40, 66), ("fucker", .54, 64),
               ("im", .26, 66), ("gayest", .54, 68), ("of", .22, 66), ("all", .92, 64)),
    # 5 words; 2.40 s raw (was 2.36)
    "ts3_2": W(("eat", .28, 64), ("my", .17, 64), ("giant", .38, 66), ("robot", .44, 66), ("ass", .89, 64)),
    # 8 words; 2.66 s raw (was 2.44)
    "ts3_3": W(("climb", .32, 66), ("tin", .20, 64), ("can", .22, 64), ("ill", .22, 66), ("shit", .28, 66),
               ("from", .18, 64), ("the", .14, 64), ("top", .86, 64)),
}
ORDER = ["a1_v5", "ts3_2", "ts3_3"]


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
    src = os.path.join(work, "soulx3"); out = os.path.join(work, "soulx7")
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

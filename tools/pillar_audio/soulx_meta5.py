"""SoulX-Singer targets, revision 5 (user lyric sheet + pace): re-rendered INTRO Jeff lines.
  intro_s5_b  S1 line 2 (29.143): "Gayness trumps all, I'm a fucking show!"          (was "... and I'm not letting go!")
  a1_v5       Act 1 (14.600):     "I'm not dead mother fucker. I'm gayest of all!"   (was "Gayness is the best trait of all!")
  s2b_v5      S2 line 2 (43.429): "I am the king — and I'm ten feet tall!"           (was "Jeff is the king — and I'm ten feet tall!")
  ts3_1..4    S3 tower taunts (50.571, 54.143, 57.714, 61.286):
              "I am ten feet tall tall tall!" / "Eat my giant robot ass!" / "Climb tin can — I'll shit from the top!" /
              "I could shit a rainbow — bow down!"
All sung (SoulX Singer, same prompt from WORK/soulx3). Word durations ~0.20-0.34 s (held finals 0.80-1.0 s) keep every
line far below taunt_8's pace (5.17 words/s / 7.47 syl/s over VAD span) and inside the 3.571 s S3 slot / 3.4 s caption.
"fucking" / "fucker" explicit CMU entries (F AH1 K IH0 NG / F AH1 K ER0). Writes WORK/soulx5/{prompt.*, targets/*.json, index.json}.
Usage: python soulx_meta5.py WORK_DIR
"""
import json, os, shutil, sys
import cmudict

CMU = cmudict.dict()
for w, ph in {
    "im": [["AY1", "M"]], "jeffs": [["JH", "EH1", "F", "S"]], "gayest": [["G", "EY1", "IH0", "S", "T"]],
    "fucking": [["F", "AH1", "K", "IH0", "NG"]], "fucker": [["F", "AH1", "K", "ER0"]],
    "robot": [["R", "OW1", "B", "AA2", "T"]],
}.items():
    CMU.setdefault(w, ph)
LEAD, GAP = 0.12, 0.12


def phon(w):
    return "en_" + "-".join(CMU[w.lower()][0])


def W(*rows):
    return [(w, round(d, 3), m) for w, d, m in rows]


TARGETS = {
    # 10 words, 12 syls, 3.64 s (slow Act-1 delivery; old a1 was 3.64 s / 7 words)
    "a1_v5": W(("im", .30, 64), ("not", .22, 64), ("dead", .34, 66), ("mother", .40, 66), ("fucker", .50, 64),
               ("im", .24, 66), ("gayest", .40, 68), ("of", .16, 66), ("all", .84, 64)),
    # 7 words, 9 syls, 2.48 s
    "intro_s5_b": W(("gayness", .28, 64), ("trumps", .22, 66), ("all", .30, 68), ("im", .18, 68),
                    ("a", .12, 66), ("fucking", .42, 64), ("show", .72, 64)),
    # 9 words, 9 syls, 2.56 s (contour of old s8b, ~10% slower)
    "s2b_v5": W(("i", .21, 64), ("am", .12, 64), ("the", .10, 66), ("king", .39, 68), ("and", .14, 68),
                ("im", .13, 69), ("ten", .20, 69), ("feet", .23, 68), ("tall", .80, 64)),
    # S3 tower taunts: each ~2.4-2.6 s raw (fits 3.571 s slot; echo copy ends < 3.2 s after the bar line)
    "ts3_1": W(("i", .20, 64), ("am", .16, 64), ("ten", .20, 66), ("feet", .24, 68), ("tall", .34, 68),
               ("tall", .40, 68), ("tall", .86, 64)),
    "ts3_2": W(("eat", .26, 66), ("my", .15, 64), ("giant", .34, 66), ("robot", .38, 66), ("ass", 1.00, 64)),
    "ts3_3": W(("climb", .28, 66), ("tin", .17, 64), ("can", .19, 64), ("ill", .19, 66), ("shit", .24, 66),
               ("from", .17, 64), ("the", .12, 64), ("top", .84, 64)),
    "ts3_4": W(("i", .15, 66), ("could", .23, 66), ("shit", .25, 68), ("a", .13, 64), ("rainbow", .50, 66),
               ("bow", .26, 66), ("down", .84, 64)),
}
ORDER = ["a1_v5", "intro_s5_b", "s2b_v5", "ts3_1", "ts3_2", "ts3_3", "ts3_4"]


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
    src = os.path.join(work, "soulx3"); out = os.path.join(work, "soulx5")
    os.makedirs(os.path.join(out, "targets"), exist_ok=True)
    shutil.copy(os.path.join(src, "prompt.wav"), os.path.join(out, "prompt.wav"))
    shutil.copy(os.path.join(src, "prompt.json"), os.path.join(out, "prompt.json"))
    idx = {}
    for name in ORDER:
        m = [build_target(name, TARGETS[name])]
        json.dump(m, open(os.path.join(out, "targets", name + ".json"), "w"), ensure_ascii=False)
        idx[name] = round(sum(float(x) for x in m[0]["duration"].split()), 3)
    # intro_s5_b was already rendered in soulx4/out with the identical target: render the other 6 first
    json.dump(idx, open(os.path.join(out, "index_all.json"), "w"), indent=1)
    json.dump({k: v for k, v in idx.items() if k != "intro_s5_b"}, open(os.path.join(out, "index.json"), "w"), indent=1)
    print("targets", len(idx), "total s", round(sum(idx.values()), 1))
    print(" ".join("%s=%.2f" % kv for kv in idx.items()))

"""SoulX-Singer targets, revision 4 (pace fix): re-render the 9 Jeff gameplay lines that were faster than the
reference pace of taunt_8 ("Hurry up before I shit on your whole family!", 5.17 words/s / 7.47 syl/s over VAD-trimmed
speech span, 4.95 words/s gross). Word durations are ~0.20 s/word (was 0.15-0.18 s for the fast ones) so rendered
takes land at taunt_8's pace; the wordiest lines got shorter lyrics (same crude joke):
  taunt_1  "Climb like a bitch, tin can — Jeff's up here getting gay!"          (was "You climb like a bitch, ...")
  taunt_10 "Gayest thing on this tower — you're a tin dick!"                    (was "I'm the gayest thing on this tower and you're just a tin dick!")
  taunt_11 "Gayness is the best trait of all — you ain't got it, suit!"         (dropped "and")
  shit_call "Uh-oh! Jeff's gonna blow! Take cover, tin can — shit storm!"       (was "... it's a shit storm!")
taunt_2, 5, 7, 9, 12 keep their texts at slower word durations.
Prompt copied from WORK/soulx3. Writes WORK/soulx4/{prompt.*, targets/*.json, index.json}.
Usage: python soulx_meta4.py WORK_DIR
"""
import json, os, shutil, sys
import cmudict

CMU = cmudict.dict()
for w, ph in {
    "im": [["AY1", "M"]], "jeffs": [["JH", "EH1", "F", "S"]], "thats": [["DH", "AE1", "T", "S"]],
    "ill": [["AY1", "L"]], "youre": [["Y", "UH1", "R"]], "aint": [["EY1", "N", "T"]],
    "thatll": [["DH", "AE1", "T", "AH0", "L"]], "grandmas": [["G", "R", "AE1", "N", "D", "M", "AA2", "Z"]],
    "gayest": [["G", "EY1", "IH0", "S", "T"]], "pillars": [["P", "IH1", "L", "ER0", "Z"]],
    "fuckface": [["F", "AH1", "K", "F", "EY2", "S"]], "robot": [["R", "OW1", "B", "AA2", "T"]],
}.items():
    CMU.setdefault(w, ph)
LEAD, GAP = 0.12, 0.12


def phon(w):
    return "en_" + "-".join(CMU[w.lower()][0])


def W(*rows):
    return [(w, round(d, 3), m) for w, d, m in rows]


TARGETS = {
    # 11 words, word sum 2.20 -> target 2.44 s (was 2.16)
    "taunt_1": W(("climb", .20, 64), ("like", .12, 66), ("a", .08, 64), ("bitch", .22, 66), ("tin", .15, 64),
                 ("can", .16, 66), ("jeffs", .20, 66), ("up", .12, 64), ("here", .13, 66), ("getting", .22, 66),
                 ("gay", .60, 64)),
    # 12 words, 2.40 -> 2.64 s (was 2.23)
    "taunt_2": W(("im", .13, 64), ("gay", .24, 66), ("im", .12, 64), ("loud", .22, 66), ("and", .11, 64),
                 ("im", .13, 64), ("covered", .23, 66), ("in", .10, 64), ("shit", .22, 66), ("bow", .15, 64),
                 ("down", .17, 66), ("suit", .58, 64)),
    # 11 words, 2.20 -> 2.44 s (was 2.16)
    "taunt_5": W(("that", .13, 64), ("pillars", .21, 66), ("the", .08, 64), ("only", .18, 66), ("thing", .18, 66),
                 ("thatll", .14, 64), ("touch", .20, 66), ("you", .11, 64), ("tonight", .24, 66), ("tin", .14, 64),
                 ("can", .59, 64)),
    # 10 words, 2.03 -> 2.27 s (was 2.15)
    "taunt_7": W(("jeffs", .20, 64), ("ten", .15, 64), ("feet", .19, 66), ("of", .09, 64), ("gay", .17, 66),
                 ("steel", .30, 68), ("baby", .22, 66), ("suck", .20, 66), ("on", .09, 64), ("that", .42, 64)),
    # 10 words, 2.00 -> 2.24 s (was 2.03)
    "taunt_9": W(("you", .14, 64), ("call", .19, 66), ("that", .12, 64), ("a", .08, 64), ("punch", .22, 68),
                 ("my", .11, 64), ("grandmas", .24, 66), ("ass", .21, 66), ("hits", .15, 64), ("harder", .54, 64)),
    # NEW shorter text: 9 words, 1.80 -> 2.04 s (was 13 words, 2.13)
    "taunt_10": W(("gayest", .24, 68), ("thing", .15, 66), ("on", .09, 64), ("this", .11, 64), ("tower", .24, 66),
                  ("youre", .14, 66), ("a", .07, 64), ("tin", .14, 64), ("dick", .62, 64)),
    # NEW shorter text: 12 words, 2.40 -> 2.64 s (was 13 words, 2.30)
    "taunt_11": W(("gayness", .25, 64), ("is", .11, 64), ("the", .08, 66), ("best", .20, 68), ("trait", .22, 69),
                  ("of", .09, 66), ("all", .22, 66), ("you", .12, 64), ("aint", .15, 66), ("got", .14, 64),
                  ("it", .14, 64), ("suit", .68, 64)),
    # 11 words, 2.20 -> 2.44 s (was 2.16)
    "taunt_12": W(("eat", .18, 64), ("shit", .20, 66), ("and", .10, 64), ("die", .21, 66), ("little", .18, 66),
                  ("suit", .19, 68), ("jeffs", .20, 66), ("the", .08, 64), ("king", .20, 68), ("up", .10, 64),
                  ("here", .56, 64)),
    # NEW shorter text: 11 spoken words (uh, oh), 2.20 -> 2.44 s (was 12 words, 2.14)
    "shit_call": W(("uh", .15, 66), ("oh", .17, 64), ("jeffs", .19, 66), ("gonna", .21, 66), ("blow", .25, 64),
                   ("take", .14, 66), ("cover", .19, 66), ("tin", .12, 64), ("can", .13, 64), ("shit", .20, 66),
                   ("storm", .45, 64)),
}
ORDER = ["taunt_1", "taunt_2", "taunt_5", "taunt_7", "taunt_9", "taunt_10", "taunt_11", "taunt_12", "shit_call"]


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
    src = os.path.join(work, "soulx3"); out = os.path.join(work, "soulx4")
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

"""SoulX-Singer targets, revision 3: 4 crude tower-taunt lines sung in intro s3 (old S7 slot) + 12 gameplay taunts
(taunt_1..12). Same prompt as revision 2 (copied from WORK/soulx2). Writes WORK/soulx3/{prompt.*, targets/*.json, index.json}.

Usage: python soulx_meta3.py WORK_DIR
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
    # ---- intro s3: Giant Robot Jeff taunts from the tower (bars 16, 18, 20, 22; ~2.2 s targets)
    "ts3_1": W(("listen", .22, 64), ("up", .13, 64), ("little", .17, 66), ("suit", .19, 68), ("jeffs", .18, 68),
               ("ten", .16, 69), ("feet", .19, 68), ("of", .10, 66), ("gay", .14, 68), ("steel", .52, 64)),
    "ts3_2": W(("gayness", .22, 64), ("trumps", .17, 66), ("all", .22, 68), ("bitch", .19, 68), ("now", .12, 66),
               ("eat", .14, 66), ("my", .10, 64), ("giant", .18, 66), ("robot", .18, 68), ("ass", .46, 64)),
    "ts3_3": W(("keep", .20, 64), ("climbing", .24, 68), ("tin", .14, 66), ("can", .16, 64), ("ill", .13, 64),
               ("shit", .17, 66), ("on", .10, 64), ("you", .12, 64), ("from", .11, 66), ("the", .09, 64),
               ("top", .50, 64)),
    "ts3_4": W(("jeffs", .20, 66), ("so", .14, 66), ("gay", .20, 68), ("i", .10, 64), ("could", .17, 66),
               ("shit", .18, 68), ("a", .09, 64), ("rainbow", .24, 66), ("bow", .20, 68), ("down", .48, 64)),
    # ---- gameplay taunts (talk-sung, Jeff SoulX voice)
    "taunt_1": W(("you", .13, 64), ("climb", .17, 66), ("like", .11, 64), ("a", .08, 64), ("bitch", .18, 66),
                 ("tin", .13, 64), ("can", .14, 64), ("jeffs", .17, 66), ("up", .10, 64), ("here", .10, 64),
                 ("getting", .17, 64), ("gay", .44, 64)),
    "taunt_2": W(("im", .11, 64), ("gay", .20, 66), ("im", .10, 64), ("loud", .18, 66), ("and", .10, 64),
                 ("im", .11, 64), ("covered", .20, 66), ("in", .09, 64), ("shit", .18, 66), ("bow", .14, 64),
                 ("down", .16, 64), ("suit", .42, 64)),
    "taunt_3": W(("gayness", .24, 64), ("trumps", .18, 66), ("all", .24, 68), ("fuckface", .28, 66),
                 ("deal", .18, 66), ("with", .11, 64), ("it", .38, 64)),
    "taunt_4": W(("jeffs", .22, 66), ("so", .15, 66), ("gay", .22, 68), ("i", .11, 64), ("could", .18, 66),
                 ("shit", .20, 68), ("a", .10, 64), ("rainbow", .58, 64)),
    "taunt_5": W(("that", .12, 64), ("pillars", .20, 66), ("the", .08, 64), ("only", .17, 66), ("thing", .17, 66),
                 ("thatll", .13, 64), ("touch", .18, 66), ("you", .10, 64), ("tonight", .22, 66), ("tin", .13, 64),
                 ("can", .42, 64)),
    "taunt_6": W(("no", .17, 66), ("fair", .21, 64), ("my", .12, 66), ("hat", .22, 64), ("bitch", .22, 66),
                 ("thats", .13, 64), ("so", .13, 64), ("not", .12, 64), ("gay", .48, 64)),
    "taunt_7": W(("jeffs", .19, 64), ("ten", .14, 64), ("feet", .18, 66), ("of", .09, 64), ("gay", .15, 66),
                 ("steel", .30, 68), ("baby", .19, 66), ("suck", .18, 66), ("on", .09, 64), ("that", .40, 64)),
    "taunt_8": W(("hurry", .22, 64), ("up", .12, 66), ("before", .22, 66), ("i", .10, 64), ("shit", .20, 66),
                 ("on", .11, 64), ("your", .11, 64), ("whole", .18, 66), ("family", .58, 64)),
    "taunt_9": W(("you", .13, 64), ("call", .17, 66), ("that", .11, 64), ("a", .08, 64), ("punch", .20, 68),
                 ("my", .10, 64), ("grandmas", .22, 66), ("ass", .20, 66), ("hits", .14, 64), ("harder", .44, 64)),
    "taunt_10": W(("im", .10, 64), ("the", .08, 64), ("gayest", .22, 68), ("thing", .14, 66), ("on", .08, 64),
                  ("this", .10, 64), ("tower", .20, 66), ("and", .09, 64), ("youre", .12, 66), ("just", .11, 64),
                  ("a", .07, 64), ("tin", .12, 64), ("dick", .46, 64)),
    "taunt_11": W(("gayness", .23, 64), ("is", .10, 64), ("the", .08, 66), ("best", .18, 68), ("trait", .20, 69),
                  ("of", .08, 66), ("all", .20, 66), ("and", .09, 64), ("you", .10, 64), ("aint", .13, 66),
                  ("got", .12, 64), ("it", .13, 64), ("suit", .42, 64)),
    "taunt_12": W(("eat", .17, 64), ("shit", .19, 66), ("and", .09, 64), ("die", .19, 66), ("little", .16, 66),
                  ("suit", .17, 68), ("jeffs", .17, 66), ("the", .08, 64), ("king", .19, 68), ("up", .09, 64),
                  ("here", .42, 64)),
}
ORDER = ["ts3_1", "ts3_2", "ts3_3", "ts3_4", "taunt_3", "taunt_4", "taunt_6", "taunt_8", "taunt_9", "taunt_1",
         "taunt_2", "taunt_5", "taunt_7", "taunt_10", "taunt_12", "taunt_11"]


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
    src = os.path.join(work, "soulx2"); out = os.path.join(work, "soulx3")
    os.makedirs(os.path.join(out, "targets"), exist_ok=True)
    shutil.copy(os.path.join(src, "prompt.wav"), os.path.join(out, "prompt.wav"))
    shutil.copy(os.path.join(src, "prompt.json"), os.path.join(out, "prompt.json"))
    idx = {}
    for name in ORDER:
        m = [build_target(name, TARGETS[name])]
        json.dump(m, open(os.path.join(out, "targets", name + ".json"), "w"))
        idx[name] = round(sum(float(x) for x in m[0]["duration"].split()), 3)
    json.dump(idx, open(os.path.join(out, "index.json"), "w"), indent=1)
    print("targets", len(idx), "total s", round(sum(idx.values()), 1))
    print(" ".join("%s=%.2f" % kv for kv in idx.items()))

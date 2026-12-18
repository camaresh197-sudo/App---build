"""SoulX-Singer targets, revision 2 (134.4 BPM, Jeff's voice for ALL Jeff lines).
Builds prompt copy + targets under WORK/soulx2. Reuses the prompt from the v1 dir (prompt built from shipped C4.ogg).
Usage: python soulx_meta2.py WORK_DIR [V1_SOULX_DIR]"""
import json, os, shutil, sys
import cmudict

SR, HOP = 24000, 480
CMU = cmudict.dict()
CMU.setdefault("im", [["AY1", "M"]])
CMU.setdefault("gayness", [["G", "EY1", "N", "AH0", "S"]])
CMU.setdefault("redline", [["R", "EH1", "D", "L", "AY2", "N"]])
CMU.setdefault("letting", [["L", "EH1", "T", "IH0", "NG"]])
CMU["itd"] = [["IH1", "T", "AH0", "D"]]
CMU["thats"] = [["DH", "AE1", "T", "S"]]
CMU["jeffs"] = [["JH", "EH1", "F", "S"]]
CMU.setdefault("its", [["IH1", "T", "S"]])
CMU.setdefault("cant", [["K", "AE1", "N", "T"]])
LEAD, GAP = 0.12, 0.12


def phon(w):
    return "en_" + "-".join(CMU[w.lower()][0])


TARGETS = {
    # ---- Act 1 slow a cappella line + reprise (S8)
    "a1": [("gayness", .44, 64), ("is", .22, 64), ("the", .20, 66), ("best", .52, 68), ("trait", .62, 69), ("of", .22, 68), ("all", 1.18, 64)],
    # ---- new S8 second line
    "s8b": [("jeff", .22, 64), ("is", .12, 64), ("the", .10, 66), ("king", .40, 68), ("and", .14, 68), ("im", .13, 69),
            ("ten", .20, 69), ("feet", .24, 68), ("tall", .84, 64)],
    # ---- S2
    "s2a": [("steel", .24, 64), ("on", .16, 64), ("my", .14, 66), ("back", .34, 68), ("sun", .24, 66), ("in", .13, 66), ("my", .15, 68), ("eyes", .80, 64)],
    "s2b": [("one", .20, 64), ("tall", .28, 68), ("pillar", .42, 68), ("one", .22, 66), ("big", .26, 66), ("surprise", .88, 64)],
    # ---- S3
    "s3a": [("suit", .24, 64), ("up", .16, 64), ("suit", .24, 66), ("up", .16, 66), ("here", .22, 68), ("we", .15, 68), ("come", .62, 64)],
    "s3b": [("built", .26, 64), ("like", .14, 64), ("thunder", .42, 68), ("beating", .34, 66), ("like", .14, 66), ("a", .10, 64), ("drum", .82, 64)],
    # ---- S4
    "s4a": [("hand", .30, 64), ("over", .24, 66), ("hand", .34, 68), ("up", .16, 68), ("the", .12, 66), ("redline", .98, 64)],
    "s4b": [("power", .32, 64), ("to", .13, 66), ("the", .11, 66), ("max", .52, 68), ("pillar", .34, 68), ("punch", .76, 64)],
    # ---- S6
    "s6a": [("im", .20, 64), ("the", .11, 64), ("best", .42, 68), ("yes", .22, 66), ("im", .14, 66), ("coming", .30, 68), ("for", .12, 66), ("jeff", .80, 64)],
    "s6b": [("one", .20, 64), ("tall", .28, 68), ("pillar", .42, 68), ("one", .20, 66), ("giant", .42, 68), ("step", .80, 64)],
    # ---- hooks
    "go3": [("go", .22, 64), ("go", .20, 64), ("go", .58, 64)],
    "go1": [("go", .56, 64)],
    "punch": [("pillar", .22, 69), ("punch", .70, 64)],
    # ---- spoken/shouted taunts (talk-sung in Jeff's voice)
    "taunt_1": [("you", .15, 64), ("thought", .16, 65), ("itd", .13, 64), ("be", .10, 64), ("easy", .26, 66), ("this", .14, 64),
                ("is", .10, 64), ("just", .13, 64), ("the", .08, 64), ("start", .18, 65), ("of", .09, 64), ("the", .09, 64), ("show", .42, 64)],
    "taunt_2": [("i", .10, 64), ("am", .12, 64), ("jeff", .26, 66), ("i", .10, 64), ("am", .12, 64), ("jeff", .26, 68), ("and", .12, 64),
                ("you", .14, 64), ("know", .16, 64), ("im", .12, 64), ("so", .12, 66), ("gay", .42, 64)],
    "taunt_3": [("gayness", .24, 64), ("trumps", .20, 66), ("all", .26, 68), ("so", .12, 64), ("get", .14, 66), ("out", .12, 64),
                ("of", .10, 64), ("my", .10, 64), ("way", .44, 64)],
    "taunt_4": [("climb", .22, 64), ("climb", .20, 66), ("little", .18, 64), ("suit", .16, 64), ("climb", .22, 66), ("try", .14, 64),
                ("to", .09, 64), ("get", .12, 64), ("up", .10, 64), ("here", .12, 66), ("and", .09, 64), ("kiss", .14, 66),
                ("my", .09, 64), ("butt", .40, 64)],
    "taunt_5": [("eat", .18, 64), ("my", .10, 64), ("shit", .20, 66), ("tin", .14, 64), ("can", .16, 64), ("here", .14, 66),
                ("comes", .16, 64), ("the", .09, 64), ("brown", .44, 64)],
    "taunt_6": [("no", .18, 66), ("fair", .22, 64), ("my", .14, 66), ("hat", .22, 64), ("thats", .12, 66), ("so", .14, 64),
                ("not", .12, 64), ("gay", .42, 64)],
    "shit_call": [("uh", .14, 64), ("oh", .16, 66), ("jeffs", .16, 66), ("gonna", .18, 66), ("blow", .28, 68), ("take", .16, 66),
                  ("cover", .20, 66), ("tin", .12, 64), ("can", .12, 64), ("its", .11, 64), ("a", .08, 64), ("shit", .16, 66), ("storm", .40, 64)],
}


def build_target(name, words, scale=1.0):
    dur, text, ph, pitch, ntype = [LEAD], ["<SP>"], ["<SP>"], [0], [1]
    for w, d, m in words:
        dur.append(round(d * scale, 3)); text.append(w); ph.append(phon(w)); pitch.append(int(m)); ntype.append(2)
    dur.append(GAP); text.append("<SP>"); ph.append("<SP>"); pitch.append(0); ntype.append(1)
    assert len(dur) == len(text) == len(ph) == len(pitch) == len(ntype)
    return {"index": name, "language": "English", "time": [0, int(round(sum(dur) * 1000))],
            "duration": " ".join(f"{d:.3f}" for d in dur), "text": " ".join(text), "phoneme": " ".join(ph),
            "note_pitch": " ".join(map(str, pitch)), "note_type": " ".join(map(str, ntype)), "f0": ""}


if __name__ == "__main__":
    work = os.path.abspath(sys.argv[1])
    v1 = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.dirname(work.rstrip("\\/"))
    out = os.path.join(work, "soulx2")
    os.makedirs(os.path.join(out, "targets"), exist_ok=True)
    src = os.path.join(os.environ.get("TEMP", "."), "opencode", "pillar_soulx")
    shutil.copy(os.path.join(src, "prompt.wav"), os.path.join(out, "prompt.wav"))
    shutil.copy(os.path.join(src, "prompt.json"), os.path.join(out, "prompt.json"))
    idx = {}
    only = os.environ.get("TARGETS")
    for name, words in TARGETS.items():
        if only and name not in only.split(","):
            continue
        sc = 1.0 if name == "a1" else (0.84 if name.startswith("taunt") or name == "shit_call" else 0.88)
        m = [build_target(name, words, sc)]
        json.dump(m, open(os.path.join(out, "targets", name + ".json"), "w"))
        idx[name] = round(sum(float(x) for x in m[0]["duration"].split()), 3)
    json.dump(idx, open(os.path.join(out, "index.json"), "w"), indent=1)
    print("targets", len(idx), "total sung s", round(sum(idx.values()), 1))
    for k, v in idx.items():
        print(" ", k, v)

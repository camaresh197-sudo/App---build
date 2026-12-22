"""SoulX-Singer targets, revision 6 (user lyric sheet 2026-12-21). ONE directory with every Jeff line the intro needs
(WORK/soulx8: prompt + targets), because the earlier takes (soulx1..5) lived on another PC.
  intro_s5_b  "Gayness trumps all, I'm a fucking fag!"          (rev 5: "... fucking show!")
  s2b_v6      "I am the Fag, and I'm ten feet tall!"            (rev 5: "I am the king — ...")
  ts3_2       "Eat my robot anus!"                              (rev 5: "Eat my giant robot ass!")
  ts3_3       "Try to climb, I'll shit you right down!"         (rev 5: "Climb tin can — I'll shit from the top!")
  die_idol    "Die you idol!"                                   (NEW: finale card 3 "GO! GO! GO! Die you idol!")
  unchanged text, re-rendered here: a1_v5, intro_s5_a, a1, ts3_1, ts3_4, go1, go3.
Prompt = godot/hula/audio/vox/C4.ogg (same as every earlier revision, soulx_meta.build_prompt).
Usage: python soulx_meta8.py WORK_DIR   (writes WORK_DIR/soulx8/{prompt.*, targets/*.json, index.json})"""
import json, os, sys
import soulx_meta, soulx_meta2, soulx_meta5

M5, M2, M1 = soulx_meta5.TARGETS, soulx_meta2.TARGETS, soulx_meta.TARGETS
for w, ph in {"fag": [["F", "AE1", "G"]], "anus": [["EY1", "N", "AH0", "S"]], "idol": [["AY1", "D", "AH0", "L"]],
              "ill": [["AY1", "L"]], "die": [["D", "AY1"]], "right": [["R", "AY1", "T"]]}.items():
    for m in (soulx_meta, soulx_meta2, soulx_meta5):
        if hasattr(m, "CMU"):
            m.CMU.setdefault(w, ph)

W = soulx_meta5.W
T = {
    "a1_v5": M5["a1_v5"], "ts3_1": M5["ts3_1"], "ts3_4": M5["ts3_4"],
    "intro_s5_a": M1["intro_s5_a"], "a1": M2["a1"], "go3": M2["go3"], "go1": M2["go1"],
    "intro_s5_b": W(("gayness", .28, 64), ("trumps", .22, 66), ("all", .30, 68), ("im", .18, 68),
                    ("a", .12, 66), ("fucking", .42, 64), ("fag", .72, 64)),
    "s2b_v6": W(("i", .21, 64), ("am", .12, 64), ("the", .10, 66), ("fag", .39, 68), ("and", .14, 68),
                ("im", .13, 69), ("ten", .20, 69), ("feet", .23, 68), ("tall", .80, 64)),
    "ts3_2": W(("eat", .26, 66), ("my", .15, 64), ("robot", .38, 66), ("anus", 1.00, 64)),
    "ts3_3": W(("try", .22, 66), ("to", .12, 64), ("climb", .28, 66), ("ill", .19, 66), ("shit", .24, 66),
               ("you", .15, 64), ("right", .20, 64), ("down", .84, 64)),
    "die_idol": W(("die", .36, 68), ("you", .22, 66), ("idol", .90, 64)),
    # rev 8 (2026-12-22): Jeff slaps the suit off the stage in the finale
    "off_stage": W(("get", .20, 66), ("off", .24, 68), ("my", .18, 66), ("stage", .52, 68), ("bitch", .70, 64)),
}
# scale: go cards were rendered at 0.88 in rev 2; everything else at 1.0
SCALE = {"go3": 0.88, "go1": 0.88}

if __name__ == "__main__":
    work = os.path.abspath(sys.argv[1]); out = os.path.join(work, "soulx8")
    os.makedirs(os.path.join(out, "targets"), exist_ok=True)
    soulx_meta.build_prompt(out)
    idx = {}
    for name, words in T.items():
        if name in ("go3", "go1"):
            m = [soulx_meta2.build_target(name, words, SCALE[name])]
        else:
            m = [soulx_meta5.build_target(name, words)]
        json.dump(m, open(os.path.join(out, "targets", name + ".json"), "w"), ensure_ascii=False)
        idx[name] = round(sum(float(x) for x in m[0]["duration"].split()), 3)
    json.dump(idx, open(os.path.join(out, "index.json"), "w"), indent=1)
    print("targets", len(idx), "total s", round(sum(idx.values()), 1)); print(idx)

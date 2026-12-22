"""SoulX-Singer targets, revision 9 (2026-12-22): Jeff's death ballad (outro) + the calls of boss phases 2 and 3.
The ballad runs at half time (67.2 BPM, bar 3.5714 s) in C# minor; build_outro.py puts the takes on its bars.
Usage: python soulx_meta9.py WORK   (writes WORK/soulx9/{prompt.*, targets/*.json, index.json}); then soulx_run.py as for soulx8."""
import json, os, sys
import soulx_meta, soulx_meta2, soulx_meta5
for w, ph in {"encore": [["AA1", "N", "K", "AO2", "R"]], "thong": [["TH", "AO1", "NG"]], "sparkly": [["S", "P", "AA1", "R", "K", "L", "IY0"]],
              "cant": [["K", "AE1", "N", "T"]], "patrick": [["P", "AE1", "T", "R", "IH0", "K"]], "ow": [["AW1"]]}.items():
    for m in (soulx_meta, soulx_meta2, soulx_meta5):
        if hasattr(m, "CMU"): m.CMU.setdefault(w, ph)
W = soulx_meta5.W
T = {
    "o1": W(("my", .28, 61), ("heart", .72, 64), ("my", .24, 64), ("big", .32, 66), ("gay", .46, 68), ("beating", .46, 66), ("heart", .80, 64)),
    "o2": W(("i", .20, 61), ("was", .20, 64), ("a", .12, 64), ("legend", .56, 68), ("i", .18, 66), ("was", .18, 66), ("a", .12, 64), ("work", .36, 69), ("of", .16, 68), ("art", .92, 64)),
    "o3": W(("dim", .38, 69), ("the", .18, 68), ("lights", .56, 68), ("and", .20, 66), ("play", .44, 66), ("my", .24, 64), ("song", 1.00, 66)),
    "o4": W(("bury", .46, 69), ("me", .30, 68), ("in", .20, 66), ("my", .24, 66), ("sparkly", .62, 68), ("thong", 1.20, 61)),
    "o5": W(("tell", .32, 64), ("patrick", .56, 66), ("he", .20, 66), ("cant", .36, 68), ("have", .24, 66), ("my", .24, 66), ("shoes", 1.10, 69)),
    "o6": W(("so", .46, 66), ("cold", .92, 64), ("so", .46, 64), ("gay", 1.20, 61)),
    "o7": W(("gayness", .74, 68), ("never", .66, 71), ("dies", 2.00, 73)),
    "o8": W(("encore", .80, 68)),
    "p2": W(("dance", .28, 68), ("break", .34, 68), ("bitch", .40, 64), ("keep", .20, 66), ("up", .22, 66), ("or", .16, 64), ("burn", .30, 68), ("up", .60, 64)),
    "p3": W(("you", .18, 64), ("cracked", .30, 68), ("my", .16, 66), ("shell", .50, 69), ("now", .22, 66), ("you", .14, 64), ("get", .20, 66), ("all", .30, 69), ("of", .14, 66), ("me", .80, 64)),
    "rude": W(("ow", .40, 69), ("rude", .60, 64)),
}
if __name__ == "__main__":
    out = os.path.join(os.path.abspath(sys.argv[1]), "soulx9"); os.makedirs(os.path.join(out, "targets"), exist_ok=True)
    soulx_meta.build_prompt(out); idx = {}
    for name, words in T.items():
        m = [soulx_meta5.build_target(name, words)]
        json.dump(m, open(os.path.join(out, "targets", name + ".json"), "w"), ensure_ascii=False)
        idx[name] = round(sum(float(x) for x in m[0]["duration"].split()), 3)
    json.dump(idx, open(os.path.join(out, "index.json"), "w"), indent=1); print(idx)

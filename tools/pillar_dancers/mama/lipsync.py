"""Bakes mama's mouth for the GO! GO! GO! shouts, the only words she joins in on (user, 2026-12-21).
python3 lipsync.py  -> godot/hula/data/data_mama_lipsync.json, events [t0, t1, viseme index, weight] in seconds of pillar_intro.ogg.
Every GO card plays the same vocal sample, so the offsets below were measured once on the mix (350-2800 Hz energy)."""
import json, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../godot/hula/data/")
GO = [(.06, .26), (.31, .47), (.58, .96)]; EXTRA = (1.50, 1.78)          # EXTRA: the lone fourth GO! on the "— GO!" card
VIS = ["v_IH", "v_OH", "v_OO"]; ev = []
for c in json.load(open(D + "data_pillar_audio.json"))["intro"]["captions"]:
    if not c["text"].startswith("GO! GO! GO!"): continue
    for a, b in GO + ([EXTRA] if "— GO!" in c["text"] else []):
        t = c["t"]; g = a + .04; m = g + (b - g) * .62
        ev += [[round(t + a - .02, 3), round(t + g, 3), 0, .45], [round(t + g, 3), round(t + m, 3), 1, 1.0], [round(t + m, 3), round(t + b, 3), 2, .9]]
json.dump({"visemes": VIS, "intro": ev}, open(D + "data_mama_lipsync.json", "w"), separators=(",", ":")); print("GO shouts", len(ev) // 3)

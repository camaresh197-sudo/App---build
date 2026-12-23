"""SoulX-Singer targets for the title song "Piece of Shit" (A, 150 BPM, straight eighths).
Usage: python3 soulx_meta_title.py WORK  ->  WORK/{prompt.*, targets/*.json, index.json}; then tools/pillar_audio/soulx_run.py.
Every line is [(word, beats, midi)]; word None = rest. A line starts half a beat BEFORE its bar (the pickup) and lasts 8 beats.
Verse and chorus 1 are the user's approved words (2026-12-23): do not change them."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pillar_audio"))
import soulx_meta as SM
BEAT = 60.0 / 150.0; PICK = .5
for w, ph in {"va": ["V", "AA0"], "que": ["K", "EH1"], "ro": ["R", "OW0"], "a": ["AH0"], "grand": ["G", "R", "AE1", "N", "D"], "gran": ["G", "R", "AE1", "N", "D"], "ma": ["M", "AA0"], "kid": ["K", "IH1", "D"], "ney": ["N", "IY0"], "christ": ["K", "R", "IH1", "S"], "mas": ["M", "AH0", "S"],
              "gain": ["G", "EH1", "N"], "fuck": ["F", "AH1", "K"], "ing": ["IH0", "NG"], "shit": ["SH", "IH1", "T"], "mis": ["M", "IH0", "S"], "take": ["T", "EY1", "K"], "puked": ["P", "Y", "UW1", "K", "T"], "pissed": ["P", "IH1", "S", "T"], "pawned": ["P", "AO1", "N", "D"], "folks": ["F", "OW1", "K", "S"], "the": ["DH", "AH0"], "thats": ["DH", "AE1", "T", "S"], "im": ["AY1", "M"], "id": ["AY1", "D"]}.items(): SM.CMU[w] = [ph]
R = lambda b: (None, b, 0)
def verse(w, n, long=False):                 # ten words on the verse's one rhythm; long = the second one is held and the third is short
    d = [.5, 1.5 if long else 1, .5, .5, 1, .5, .5, 1, 1, 1]; d = d[:2] + d[3:] if long else d; assert len(w) == len(n) == len(d), (w, len(w), len(d)); return list(zip(w, d, n)) + [R(.5)]
S = str.split
def shout(w, n): return [R(.5), ("piece", .5, 69), ("of", .5, 69), ("shit", .85, 64), R(.15), ("piece", .5, 69), ("of", .5, 69), ("shit", .85, 64), R(.15)] + list(zip(w, (1, 1, 1), n)) + [R(.5)]
LINES = {
    "v1": ("I am a vaquero, a piece of shit", verse(S("i am a va que ro a piece of shit"), [57, 57, 57, 55, 60, 57, 55, 57, 55, 52])),
    "v2": ("I robbed your grandma, I'm proud of it", verse(S("i robbed your gran ma i'm proud of it"), [57, 57, 55, 60, 57, 55, 57, 55, 52], True)),
    "v3": ("I owe ten grand to a guy named Chuck", [("i", .5, 57), ("owe", 1, 62), ("ten", 1, 62), ("grand", 1, 62), ("to", .5, 60), ("a", .5, 57), ("guy", 1, 62), ("named", 1, 60), ("chuck", 1, 57), R(.5)]),
    "v4": ("I sold his kidney and bought a truck", verse(S("i sold his kid ney and bought a truck"), [59, 64, 62, 64, 62, 59, 64, 64, 68], True)),
    "c1": ("Piece of shit, piece of shit, yeah that's me", shout(S("yeah that's me"), (66, 64, 62))),
    "c2": ("I took a dump in the Christmas tree", verse(S("i took a dump in the christ mas tree"), [61, 61, 61, 64, 64, 64, 64, 62, 59], True)),
    "c3": ("Piece of shit, piece of shit, what a man", shout(S("what a man"), (66, 66, 69))),
    "c4": ("I'd do it again and I fucking can", verse(S("i'd do it a gain and i fuck ing can"), [64, 68, 68, 68, 66, 64, 64, 66, 68, 69])),
    "w1": ("I puked on a bride and I ate her cake", verse(S("i puked on a bride and i ate her cake"), [57, 57, 57, 55, 60, 57, 55, 57, 55, 52])),
    "w2": ("My mom told the judge I'm a dumb mistake", verse(S("my mom told the judge i'm a dumb mis take"), [57, 57, 57, 55, 60, 57, 55, 57, 55, 52])),
    "w3": ("I pissed in the pool at the old folks' home", verse(S("i pissed in the pool at the old folks home"), [57, 62, 62, 62, 62, 60, 57, 62, 60, 57])),
    "w4": ("I pawned my dog and I sold his bone", verse(S("i pawned my dog and i sold his bone"), [59, 64, 62, 64, 62, 59, 64, 64, 68], True)),
}
def target(name, words):
    dur, text, ph, pitch, nt = [SM.LEAD], ["<SP>"], ["<SP>"], [0], [1]
    for w, b, m in words:
        dur.append(b * BEAT); text.append(w or "<SP>"); ph.append(SM.phon(w) if w else "<SP>"); pitch.append(m if w else 0); nt.append(2 if w else 1)
    dur.append(.25); text.append("<SP>"); ph.append("<SP>"); pitch.append(0); nt.append(1); J = lambda f, v: " ".join(f(x) for x in v)
    return {"index": name, "language": "English", "time": [0, int(round(sum(dur) * 1000))], "duration": J(lambda d: f"{d:.3f}", dur), "text": " ".join(text),
            "phoneme": " ".join(ph), "note_pitch": J(str, pitch), "note_type": J(str, nt), "f0": ""}
if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); os.makedirs(out + "/targets", exist_ok=True); SM.build_prompt(out); idx = {}
    for n, (_, w) in LINES.items(): json.dump([target(n, w)], open(f"{out}/targets/{n}.json", "w")); idx[n] = round(sum(x[1] for x in w) * BEAT, 3)
    json.dump(idx, open(out + "/index.json", "w"), indent=1); print({k: round(v / BEAT, 2) for k, v in idx.items()})

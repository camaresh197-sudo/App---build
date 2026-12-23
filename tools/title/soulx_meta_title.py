"""SoulX-Singer targets for the title song "Piece of Shit" (A, 150 BPM, straight eighths).
Usage: python3 soulx_meta_title.py WORK  ->  WORK/{prompt.*, targets/*.json, index.json}; then tools/pillar_audio/soulx_run.py.
A line starts half a beat BEFORE its bar (the pickup) and lasts 8 beats. v/c/w/b/d = verse 1, chorus, verse 2, bridge, last chorus.
Verse and chorus 1 are the user's approved words (2026-12-23): do not change them. The tune was rewritten the same day ("more complicated melody")."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pillar_audio"))
import soulx_meta as SM
BEAT = 60.0 / 150.0; PICK = .5
for w, ph in {"va": ["V", "AA0"], "que": ["K", "EH1"], "ro": ["R", "OW0"], "a": ["AH0"], "grand": ["G", "R", "AE1", "N", "D"], "gran": ["G", "R", "AE1", "N", "D"], "kid": ["K", "IH1", "D"], "ney": ["N", "IY0"], "christ": ["K", "R", "IH1", "S"], "mas": ["M", "AH0", "S"],
              "gain": ["G", "EH1", "N"], "fuck": ["F", "AH1", "K"], "ing": ["IH0", "NG"], "shit": ["SH", "IH1", "T"], "mis": ["M", "IH0", "S"], "take": ["T", "EY1", "K"], "puked": ["P", "Y", "UW1", "K", "T"], "pissed": ["P", "IH1", "S", "T"], "pawned": ["P", "AO1", "N", "D"], "folks": ["F", "OW1", "K", "S"], "the": ["DH", "AH0"], "thats": ["DH", "AE1", "T", "S"], "im": ["AY1", "M"], "id": ["AY1", "D"], "fa": ["F", "AA1"], "thers": ["DH", "ER0", "Z"], "ma": ["M", "AA1"]}.items(): SM.CMU[w] = [ph]
def L(text, notes):
    """'word@beats=midi+beats=midi' = one word sung over one or more notes (a slide); '_@beats' = rest. Must add up to 8 beats."""
    o = []
    for tk in notes.split():
        w, r = tk.split("@"); o.append((None, float(r), 0) if w == "_" else (w, [(float(x.split("=")[0]), int(x.split("=")[1])) for x in r.split("+")]))
    n = sum(x[1] if x[0] is None else sum(q[0] for q in x[1]) for x in o); assert abs(n - 8) < 1e-6, (text, n); return text, o
def up(line, semi, text=None): return text or line[0], [x if x[0] is None else (x[0], [(d, m + semi) for d, m in x[1]]) for x in line[1]]
# The chords under it (build_title_song.py FORM): verse A | A7 D | F#m | B7 E7 | D | Dm A | F#7 | B7 E7; chorus A | C#7 F#m | D | D#dim E7 | A | A7 D | A F#7 | B7 E7 A;
# bridge F#m D | A E | D A | Bm C#7 | F#m D | A E | Bm G | C#7 E7; the last chorus is a tone up.
LINES = {
    "v1": L("I am a vaquero, a piece of shit", "i@.5=57 am@1=64 a@.5=62 va@.5=61 que@.5=66+.5=64 ro@.5=61 a@.5=59 piece@.5=61+.5=64 of@.5=62 shit@.5=62+1=57 _@.5"),
    "v2": L("I robbed your grandma, I'm proud of it", "i@.5=61 robbed@1=66+.5=64 your@.5=61 gran@.5=69+.5=68 ma@.5=66 i'm@.5=64 proud@1=63 of@.5=66 it@.5=64+1=59 _@.5"),
    "v3": L("I owe ten grand to a guy named Chuck", "i@.5=57 owe@1=62 ten@.5=64 grand@1=66+.5=69 to@.5=66 a@.5=64 guy@1=65 named@.5=62 chuck@.5=61+1=57 _@.5"),
    "v4": L("I sold his kidney and bought a truck", "i@.5=61 sold@1=66+.5=64 his@.5=61 kid@.5=70+.5=69 ney@.5=66 and@.5=64 bought@1=63 a@1=66 truck@1=68 _@.5"),
    "c1": L("Piece of shit, piece of shit, yeah that's me", "_@.5 piece@.5=64 of@.5=66 shit@.85=69 _@.15 piece@.5=69 of@.5=67 shit@.5=64+.35=61 _@.15 yeah@1=65 that's@.5=68 me@.5=69+1=66 _@.5"),
    "c2": L("I took a dump in the Christmas tree", "i@.5=61 took@1=62+.5=64 a@.5=66 dump@.5=69+.5=66 in@.5=64 the@.5=62 christ@1=63 mas@.5=66 tree@1.5=68 _@.5"),
    "c3": L("Piece of shit, piece of shit, what a man", "_@.5 piece@.5=64 of@.5=66 shit@.85=69 _@.15 piece@.5=69 of@.5=68 shit@.85=69 _@.15 what@1=67 a@.5=66 man@.5=64+1=66 _@.5"),
    "c4": L("I'd do it again and I fucking can", "i'd@.5=61 do@1=64 it@.5=66 a@.5=68 gain@.5=69+.5=70 and@.5=66 i@.5=64 fuck@1=66 ing@1=68 can@1=69 _@.5"),
    "w1": L("I puked on a bride and I ate her cake", "i@.5=61 puked@.5=69+.5=67 on@.5=64 a@.5=66 bride@1=67 and@.5=64 i@.5=61 ate@.5=62+.5=64 her@.5=62 cake@1.5=57 _@.5"),
    "w2": L("My mom told the judge I'm a dumb mistake", "my@.5=66 mom@1=69 told@.5=68 the@.5=66 judge@1=64 i'm@.5=61 a@.5=64 dumb@1=66 mis@.5=63 take@.5=64+1=59 _@.5"),
    "w3": L("I pissed in the pool at the old folks' home", "i@.5=57 pissed@1=62 in@.5=64 the@.5=66 pool@.5=69+.5=66 at@.5=64 the@.5=62 old@1=65 folks@.5=62 home@.5=61+1=57 _@.5"),
    "w4": L("I pawned my dog and I sold his bone", "i@.5=61 pawned@1=66+.5=64 my@.5=61 dog@.5=70+.5=69 and@.5=66 i@.5=64 sold@1=63 his@1=66 bone@1=68 _@.5"),
    # the bridge: slow, minor, and he means every word
    "b1": L("My mama cried when I came back home", "my@.5=61 ma@1=66 ma@1=68 cried@1=69+.5=68 when@.5=66 i@.5=64 came@.5=66 back@1=64 home@.5=64+.5=59 _@.5"),
    "b2": L("So I sold her teeth and I stole her phone", "so@.5=61 i@.5=62 sold@1=66 her@.5=64 teeth@1=61+.5=64 and@.5=61 i@.5=59 stole@.5=62+.5=66 her@.5=64 phone@.5=66+.5=65 _@.5"),
    "b3": L("I shit my pants at my father's grave", "i@.5=61 shit@1=66 my@.5=68 pants@.5=69+.5=71+.5=69 at@.5=66 my@.5=64 fa@1=69 thers@.5=68 grave@.5=66+1=64 _@.5"),
    "b4": L('The priest said "Son, you cannot be saved"', "the@.5=61 priest@1=62 said@.5=66 son@1=67+.5=66 you@.5=62 can@.5=64 not@1=65 be@.5=68 saved@.5=68+1=71 _@.5"),
}
LINES["d1"] = up(LINES["c1"], 2); LINES["d3"] = up(LINES["c3"], 2); LINES["d4"] = up(LINES["c4"], 2)
LINES["d2"] = L("They locked me up and I ate the key", "they@.5=63 locked@1=64+.5=66 me@.5=68 up@.5=71+.5=68 and@.5=66 i@.5=64 ate@1=65 the@.5=68 key@1.5=70 _@.5")
def target(name, words):
    dur, text, ph, pitch, nt = [SM.LEAD], ["<SP>"], ["<SP>"], [0], [1]
    for w, x in ((w, x) for w, *x in words):
        for k, (b, m) in enumerate(x[0] if w else [(x[0], 0)]): dur.append(b * BEAT); text.append(w or "<SP>"); ph.append(SM.phon(w) if w else "<SP>"); pitch.append(m); nt.append((3 if k else 2) if w else 1)
    dur.append(.25); text.append("<SP>"); ph.append("<SP>"); pitch.append(0); nt.append(1); J = lambda f, v: " ".join(f(x) for x in v)
    return {"index": name, "language": "English", "time": [0, int(round(sum(dur) * 1000))], "duration": J(lambda d: f"{d:.3f}", dur), "text": " ".join(text),
            "phoneme": " ".join(ph), "note_pitch": J(str, pitch), "note_type": J(str, nt), "f0": ""}
if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); os.makedirs(out + "/targets", exist_ok=True); SM.build_prompt(out); idx = {}
    for n, (_, w) in LINES.items(): json.dump([target(n, w)], open(f"{out}/targets/{n}.json", "w")); idx[n] = 8 * BEAT
    json.dump(idx, open(out + "/index.json", "w"), indent=1); print({k: round(v / BEAT, 2) for k, v in idx.items()})

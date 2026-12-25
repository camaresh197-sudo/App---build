"""The chili dog guy's sung lines for SoulX-Singer (128 BPM, G minor). The words are the user's (2026-12-24): do not change them. The voice is made up: a VocalSet singer (CC BY 4.0) as reference, never the user's recording (their rule).
Usage: soulx_meta_chili.py WORK REF.wav [ALIGN.json]  -> WORK/{prompt.*, targets/*.json, index.json}; then tools/pillar_audio/soulx_run.py. Every line starts on its bar."""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pillar_audio")); import soulx_meta as SM
BEAT = 60 / 128.0
for w, p in {"chi": "CH IH1", "li": "L IY0", "dogs": "D AO1 G S", "cha": "CH AA1", "its": "IH1 T S", "ih": "IH1", "tso": "T S OW0", "bee": "B IY1", "that": "DH AE1 T",      # "it's okay" = ih + tso: in one short note the "ts" eats the vowel
             "im": "AY1 M", "jake": "JH EY1 K", "yum": "Y AH1 M", "vid": "V IH1 D", "e": "IY0", "o": "OW0", "games": "G EY1 M Z", "holes": "HH OW1 L Z", "ev": "EH1 V", "ry": "R IY0", "ar": "AA1 R", "ent": "AH0 N T",
             "po": "P OW1", "ke": "K EY0", "mon": "M AA1 N", "be": "B IY0", "fore": "F AO1 R", "cause": "K AH1 Z", "kay": "K EY1", "jeffs": "JH EH1 F S", "real": "R IH1", "ly": "L IY0", "gays": "G EY1 Z", "ru": "R UW1", "in": "IH0 N", "slime": "S L AY1", "me": "M IY0", "star": "S T AA1 R", "fish": "F IH2 SH",
             "pat": "P AE1 T", "rick": "R IH0 K", "pa": "P AE1", "tricks": "T R IH0 K S", "em": "M AH0", "um": "AH1 M", "wait": "W EY1 T", "a": "AH0", "koff": "K AO1 F", "jer": "JH ER1", "butt": "B AH1 T",
             "big": "B IH1 G", "butts": "B AH1 T S", "loo": "L UH1", "king": "K IH0 NG", "at": "AE1 T", "pair": "P EH1 R", "of": "AH1 V"}.items(): SM.CMU[w] = [p.split()]
D = lambda top=70: f"chi@.5={top} li@.25=62 dogs@.75=58"      # his "chili dogs": up, then it falls
CHA = "cha@.5=67 cha@.5=67 cha@.5=67"
VG = "vid@.5=67 e@.25=67 o@.25=69 games@.75=70 _@.25"
LINES = {      # name: (text, notes, beats). The length must add up
    "i1": ("Hey it's Jake and I want to say", "hey@1=67 _@.25 its@.75=62 jake@1.5=70 _@.5 and@.5=65 i@.5=65 want@.5=67 to@.5=67 say@1.5=70 _@.5", 8),      # user, 2026-12-24
    "c1": ("Chili dogs chili dogs", f"{D()} _@.5 {D()} _@4.5", 8),
    "c2": ("Cha cha cha chili dogs I love chili dogs", f"{CHA} {D()} _@1 i@.5=65 love@.5=67 {D(72)} _@1.5", 8),
    "c3": ("Video games butt holes and chili dogs", f"{VG} butt@.5=67 holes@.75=62 _@.25 and@.5=65 _@2 {D()} _@.5", 8),
    "c4": ("Not Jeff but chili dogs", f"not@.5=67 jeff@.5=70 _@.5 but@.5=65 {D()} _@4.5", 8),
    "v1": ("Chili dogs every day", f"{D()} _@.5 ev@.5=65 ry@.5=67 day@1.5=70 _@3.5", 8),
    "v2": ("Chili dogs aren't gay", f"{D()} _@.5 ar@.5=67 ent@.4=67 _@.35 gay@1=65 _@3.75", 8),
    "v3": ("Video games and chili dogs", f"{VG} _@1.5 and@.5=65 {D()} _@2.5", 8),
    "v4": ("Cha cha cha chili dogs", f"{CHA} {D()} _@5", 8),
    "p1": ("Pokemon Pokemon and", "po@.5=67 ke@.5=67 mon@.85=74 _@.15 po@.5=65 ke@.5=65 mon@.85=72 _@1.15 and@.75=67 _@2.25", 8),
    "p2": ("Cha cha cha chili dogs cha cha chili dogs", f"{CHA} {D()} _@1 cha@.5=67 cha@.5=67 {D(72)} _@1.5", 8),
    "p3": ("Jerk off to butt holes before chili dogs", f"jerk@.5=67 off@.5=67 to@.5=65 butt@.5=70 holes@1.25=67 _@.75 be@.5=65 fore@1=67 _@.5 {D()} _@.5", 8),
    "p4": ("But not Jeff because I'm not gay", "but@.5=62 not@.5=67 jeff@.75=70 _@.25 be@.5=67 cause@.5=67 im@.5=69 not@.5=69 gay@.5=66+2.75=74 _@.75", 8),
    "b1": ("It's okay that Jeff's gay", "ih@.75=62 tso@.35=65 kay@1.65=70 _@.25 that@.75=67 _@.25 jeffs@1=69 gay@1=72+1.5=69 _@.5", 8),
    "b2": ("But not really", "_@.5 but@.5=58 not@.5=58 real@.75=62 ly@.75=55 _@5", 8),
    "b3": ("The gays ruin my love for a slimy starfish", "the@.5=62 gays@1=67 ru@.5=67 in@.5=65 my@.5=62 love@1=67 for@.5=67 a@.5=65 slime@.5=67 me@.5=65 star@.5=63 fish@1=58 _@.5", 8),
    "b4": ("Patrick's butt is m'kay with a starfish it's okay", "pa@.5=63 tricks@.5=65 butt@.75=67 is@.25=67 em@.5=65 kay@1=70 _@.25 with@.5=65 a@.25=65 star@.5=69 fish@.5=69 its@.25=67 o@.25=67 kay@1.5=65 _@.5", 8),      # user, 2026-12-24
    "b5": ("Oh wait um", "_@.5 oh@.75=65 wait@.75=60 _@2 um@.75=57 _@3.25", 8),
    "f3": ("Video games and chili dogs", f"{VG} _@1.5 and@.5=65 {D()} _@2.5", 8),
    "f4": ("Butt holes are okay", "butt@.5=67 holes@1.25=70 _@.25 are@.5=67 o@.5=69 kay@1.5=74 _@3.5", 8),
    "o1": ("Chili dogs chili dogs cha cha cha chili dogs", f"{D()} _@.5 {D()} {CHA} {D(72)} _@1.5", 8),
}
if os.environ.get("CLEAN"):      # radio version (user, 2026-12-25): no jerking off, butt holes and the "starfish" become butts; same notes, same beats
    LINES.update({
        "c3": ("Video games big butts and chili dogs", f"{VG} big@.5=67 butts@.75=62 _@.25 and@.5=65 _@2 {D()} _@.5", 8),
        "p3": ("Looking at big butts before chili dogs", f"loo@.5=67 king@.5=67 at@.5=65 big@.5=70 butts@1.25=67 _@.75 be@.5=65 fore@1=67 _@.5 {D()} _@.5", 8),
        "b3": ("The gays ruin my love for a pair of big butts", "the@.5=62 gays@1=67 ru@.5=67 in@.5=65 my@.5=62 love@1=67 for@.5=67 a@.5=65 pair@.5=67 of@.5=65 big@.5=63 butts@1=58 _@.5", 8),
        "b4": ("Patrick's butt is m'kay with a big butt it's okay", "pa@.5=63 tricks@.5=65 butt@.75=67 is@.25=67 em@.5=65 kay@1=70 _@.25 with@.5=65 a@.25=65 big@.5=69 butt@.5=69 its@.25=67 o@.25=67 kay@1.5=65 _@.5", 8),
        "f4": ("Big butts are okay", "big@.5=67 butts@1.25=70 _@.25 are@.5=67 o@.5=69 kay@1.5=74 _@3.5", 8),
    })
OCT = int(os.environ.get("OCT", "0"))      # -12 = the deep, dumb voice (tried 2026-12-24; user: "Go with the old voice")
def parse(s): return [(None, [(float(r), 0)]) if w == "_" else (w, [(float(x.split("=")[0]), int(x.split("=")[1]) + OCT) for x in r.split("+")]) for w, r in (t.split("@") for t in s.split())]
LINES = {k: (t, parse(n), b) for k, (t, n, b) in LINES.items()}
for _k, (_t, _n, _b) in LINES.items(): assert abs(sum(d for _, x in _n for d, _m in x) - _b) < 1e-6, (_k, sum(d for _, x in _n for d, _m in x))
ROOM = ("p3", "v2", "i1", "b1", "b4")      # 0.3 s more silence in front, or he swallows the first consonant: trim it off the take (ffmpeg -ss 0.30) before pick()
def target(name, notes):
    r = [(SM.LEAD + (.3 if name in ROOM else 0), "<SP>", "<SP>", 0, 1)]
    if notes[-1][0] is None: notes = notes[:-1] + [(None, [(min(notes[-1][1][0][0], .4), 0)])]      # a long silence at the end makes him hold the last word
    for w, x in notes: r += [(d * BEAT, w or "<SP>", SM.phon(w) if w else "<SP>", m, (3 if k else 2) if w else 1) for k, (d, m) in enumerate(x)]
    r.append((.2, "<SP>", "<SP>", 0, 1)); J = lambda i, f=str: " ".join(f(q[i]) for q in r)
    return {"index": name, "language": "English", "time": [0, int(round(sum(q[0] for q in r) * 1000))], "duration": J(0, lambda d: f"{d:.3f}"), "text": J(1), "phoneme": J(2), "note_pitch": J(3), "note_type": J(4), "f0": ""}
def prompt(out, ref, align=None, cut=6.2):
    import numpy as np, librosa, soundfile as sf
    y, _ = librosa.load(ref, sr=SM.SR)
    if align: ws = json.load(open(align))
    else:
        import whisper; q = whisper.load_model("small.en").transcribe(librosa.resample(y, orig_sr=SM.SR, target_sr=16000), fp16=False, temperature=0.0, word_timestamps=True, initial_prompt="Row, row, row your boat, gently down the stream.")
        ws = [(re.sub("[^a-z]", "", w["word"].lower()), w["start"], w["end"]) for s in q["segments"] for w in s["words"]]; ws = [w for w in ws if w[2] <= cut and w[0]]
    print(ws); y = y[:int((ws[-1][2] + .1) * SM.SR)]; f0, v, _ = librosa.pyin(y, fmin=60, fmax=600, sr=SM.SR, frame_length=1920, hop_length=SM.HOP); f0 = np.where(v, f0, 0.0); t = np.arange(len(f0)) * SM.HOP / SM.SR; r = []; p = 0.0
    for w, a, b in ws:
        if a - p > .05: r.append((a - p, "<SP>", "<SP>", 0, 1))
        else: a = p
        n = sum(x[-1].isdigit() for x in SM.CMU[w][0]); E = np.linspace(a, b, n + 1)
        for k in range(n): m = f0[(t >= E[k]) & (t < E[k + 1]) & (f0 > 0)]; r.append((E[k + 1] - E[k], w, SM.phon(w), int(round(69 + 12 * np.log2(np.median(m) / 440))) if len(m) else 55, 3 if k else 2))
        p = b
    r.append((len(y) / SM.SR - p, "<SP>", "<SP>", 0, 1)); J = lambda i, f=str: " ".join(f(q[i]) for q in r); print("ref notes", J(3))
    sf.write(out + "/prompt.wav", y.astype("float32"), SM.SR); json.dump([{"index": "ref", "language": "English", "time": [0, int(round(len(y) / SM.SR * 1000))], "duration": J(0, lambda d: f"{d:.3f}"), "text": J(1), "phoneme": J(2), "note_pitch": J(3), "note_type": J(4), "f0": " ".join(f"{x:.1f}" for x in f0)}], open(out + "/prompt.json", "w"))
if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); os.makedirs(out + "/targets", exist_ok=True); prompt(out, sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    for n, (_, w, b) in LINES.items(): json.dump([target(n, w)], open(f"{out}/targets/{n}.json", "w"))
    json.dump({n: b * BEAT for n, (_, _w, b) in LINES.items()}, open(out + "/index.json", "w"))

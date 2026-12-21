"""Bakes the visemes mama sings along with: python3 lipsync.py words.json CMUDICT OUT.json
words.json = whisper word timestamps of pillar_intro.ogg {"intro": [[word, start, end, prob], ...]}; the captions stay the source of truth
for the text, whisper only supplies timing (difflib alignment, gaps are interpolated). Output: events [t0, t1, viseme index, weight]."""
import sys, json, re, difflib, os
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../godot/hula/data/")
W = json.load(open(sys.argv[1]))["intro"]; caps = json.load(open(ROOT + "data_pillar_audio.json"))["intro"]["captions"]
cmu = {}
for l in open(sys.argv[2], encoding="latin1"):
    p = l.split()
    if p and p[0].lower() not in cmu: cmu[p[0].lower()] = [x for x in p[1:] if not x.isdigit()]
EX = {"gayest": "G EY1 AH0 S T", "gayness": "G EY1 N AH0 S", "fucker": "F AH1 K ER0", "fucking": "F AH1 K IH0 NG", "fag": "F AE1 G", "anus": "EY1 N AH0 S", "thrusters": "TH R AH1 S T ER0 Z", "horny": "HH AO1 R N IY0", "throbbing": "TH R AA1 B IH0 NG", "i'll": "AY1 L", "dick": "D IH1 K", "cock": "K AA1 K", "shit": "SH IH1 T"}
VIS = ["v_AA", "v_AE", "v_EE", "v_IH", "v_OH", "v_OO", "v_MBP", "v_FV", "v_L", "v_S"]
V = dict(AA="v_AA", AH="v_AA:.6", AE="v_AE", EH="v_AE:.8", EY="v_AE:.8 v_EE", IY="v_EE", IH="v_IH", AO="v_OH", OW="v_OH v_OO", UH="v_OO:.7", UW="v_OO", AW="v_AA v_OO", AY="v_AA v_EE", OY="v_OH v_EE", ER="v_OO:.55",
         M="v_MBP", B="v_MBP", P="v_MBP", F="v_FV", V="v_FV", L="v_L", TH="v_L:.7", DH="v_L:.6", W="v_OO:.9", R="v_OO:.5", S="v_S", Z="v_S", SH="v_OO:.5", ZH="v_OO:.5", CH="v_OO:.5", JH="v_OO:.5", Y="v_EE:.7", N="v_IH:.4", NG="v_IH:.4", T="v_S:.5", D="v_S:.5", K="v_IH:.5", G="v_IH:.5", HH="v_AA:.3")
norm = lambda s: re.sub(r"[^a-z']", "", s.lower())
ev, n_al, n_all, miss = [], 0, 0, set()
for c in caps:
    ws = [norm(x) for x in re.split(r"[\s—]+", c["text"]) if norm(x)]; t0, t1 = c["t"], c["t"] + c["d"]; h = [(norm(w[0]), w[1], w[2]) for w in W if t0 - .45 <= w[1] < t1]; tm = [None] * len(ws)
    for a, b, k in difflib.SequenceMatcher(None, ws, [x[0] for x in h], autojunk=False).get_matching_blocks():
        for i in range(k): tm[a + i] = [h[b + i][1], h[b + i][2]]
    n_al += sum(x is not None for x in tm); n_all += len(ws)
    i = 0
    while i < len(ws):                                              # spread unmatched words between their neighbours
        if tm[i]: i += 1; continue
        j = i
        while j < len(ws) and not tm[j]: j += 1
        a = tm[i - 1][1] if i else (h[0][1] if h else t0 + .1); un = [x for x in h if x[1] >= a - .05]; b = tm[j][0] if j < len(ws) else (un[-1][2] if un and un[-1][2] > a + .15 * (j - i) else min(t1 - .1, a + .32 * (j - i))); b = max(b, a + .12 * (j - i)); ln = [len(w) + 2 for w in ws[i:j]]; s = a
        for k in range(i, j): e = s + (b - a) * ln[k - i] / sum(ln); tm[k] = [s, e]; s = e
        i = j
    for w, (a, b) in zip(ws, tm):
        b = max(b, a + .12); b = min(b, a + .85); ph = EX[w].split() if w in EX else cmu.get(w)
        if ph is None: miss.add(w); ph = ["AH1"]
        seq = []
        for p in ph:
            q = V[re.sub(r"\d", "", p)].split(); vow = p[-1].isdigit(); ln = (2.6 if p[-1] == "1" else 1.5) if vow else .8
            for x in q: v, _, g = x.partition(":"); seq.append((VIS.index(v), float(g or 1), ln / len(q)))
        tot = sum(x[2] for x in seq); s = a
        for v, g, l in seq: e = s + (b - a) * l / tot; ev.append([round(s, 3), round(e, 3), v, g]); s = e
ev.sort(); json.dump({"visemes": VIS, "intro": ev}, open(sys.argv[3], "w"), separators=(",", ":")); print("words", n_all, "timed by audio", n_al, "events", len(ev), "missing", miss, "bytes", os.path.getsize(sys.argv[3]))

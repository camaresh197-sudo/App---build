"""Scratch: per-word hit/miss pattern (positions only, no lyric text) with note lengths per word."""
import os, sys, difflib
sys.argv += []
exec(open("ab.py").read().split("def score")[0])
asr = R._asr()
for shift in (-12, -24):
    for clip, text, notes in lines(shift):
        ws = R.clean_words(text); pat = []
        # syllables per word -> note lengths per word
        k = 0; wl = []
        for w in ws:
            ns = sum(R.is_vowel(p) for p in R.line_to_phones(w, cmu)); wl.append(round(sum(d for _, d in notes[k:k+ns]), 2)); k += ns
        for t in range(3):
            pcm = C.render(None, text, notes, t, cmu)[0]
            x = pcm.astype(np.float32) / 32768
            x16 = np.interp(np.arange(0, len(x), R.SR / 16000), np.arange(len(x)), x).astype(np.float32)
            hyp = R.clean_words(asr.transcribe(x16, language="en", fp16=False, temperature=0.0, condition_on_previous_text=False)["text"])
            ok = set()
            for a, b, n in difflib.SequenceMatcher(None, ws, hyp).get_matching_blocks():
                ok |= set(range(a, a + n))
            pat.append("".join("o" if i in ok else "x" for i in range(len(ws))))
        print(shift, clip, "word secs", wl, " ".join(pat), flush=True)

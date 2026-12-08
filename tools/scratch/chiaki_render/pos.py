"""Scratch: per-word-position hit rate under settings (no lyric text printed). Usage: pos.py TAKES"""
import difflib
exec(open("ab.py").read().split("def score")[0])
asr = R._asr()
def hits(settings, takes=TAKES, shift=-12):
    for k, v in settings.items():
        setattr(C, k, v)
    rows = []; tot = 0; ok_all = 0
    for clip, text, notes in lines(shift):
        ws = R.clean_words(text); cnt = [0] * len(ws)
        for t in range(takes):
            pcm = C.render(None, text, notes, t, cmu)[0]
            x = pcm.astype(np.float32) / 32768
            x16 = np.interp(np.arange(0, len(x), R.SR / 16000), np.arange(len(x)), x).astype(np.float32)
            hyp = R.clean_words(asr.transcribe(x16, language="en", fp16=False, temperature=0.0, condition_on_previous_text=False)["text"])
            hyp = [{"because": "cuz", "cause": "cuz", "coz": "cuz"}.get(h, h) for h in hyp]
            for a, b, n in difflib.SequenceMatcher(None, ws, hyp).get_matching_blocks():
                for i in range(a, a + n): cnt[i] += 1
        rows.append(clip + " " + "".join(str(c) for c in cnt)); ok_all += sum(cnt); tot += len(ws) * takes
    return ok_all / tot, rows
base = dict(PITCH_MODEL=True, EXPR=1.0, VELOCITY=1.0, CL_ONSET=False, MIN_CONS_FRAMES=0, FULL_VOWEL=False, PRON={})
if __name__ == "__main__":
    for name, extra in [("baseline", {}), ("cl onset", {"CL_ONSET": True}),
                        ("min consonant 4 frames", {"MIN_CONS_FRAMES": 4}),
                        ("velocity 0.8", {"VELOCITY": 0.8}), ("full vowels", {"FULL_VOWEL": True})]:
        acc, rows = hits({**base, **extra})
        print(f"{name:26s} hit {acc:6.1%}  {'  '.join(rows)}", flush=True)

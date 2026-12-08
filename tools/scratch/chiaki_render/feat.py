"""Scratch: features of each verse-1 word by position (no lyric text printed)."""
exec(open("ab.py").read().split("def score")[0])
for clip, text, notes in lines(-12):
    k = 0
    for i, w in enumerate(R.clean_words(text)):
        pr = cmu.get(w) or cmu.get(w.strip("'"))
        ph = R.arpa_to_en(pr[0]); ns = sum(R.is_vowel(p) for p in ph)
        cons = [p.split('/')[1] for p in ph if not R.is_vowel(p)]
        flags = []
        if "en/ax" in ph: flags.append("schwa")
        if any(a in ("t", "d") and b == "r" for a, b in zip(cons, cons[1:])): flags.append("tr/dr")
        if len(pr) > 1: flags.append(f"{len(pr)}prons")
        if R.is_vowel(ph[0]): flags.append("vowel-start")
        print(clip, i, f"syl={ns} phones={len(ph)} cons={len(cons)} secs={sum(d for _, d in notes[k:k+ns]):.2f} pitches={[m for m,_ in notes[k:k+ns]]}", flags)
        k += ns

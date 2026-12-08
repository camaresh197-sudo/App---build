"""Scratch: per-take WER spread and best-of-N gain (numbers only)."""
import sys, json
import numpy as np
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
import asr_score as A
R, verse = A.R, A.verse
vic = json.load(open(A.D+'data_victory.json')); lyr = json.load(open(A.D+'data_lyrics.json'))['victory_vocals']
A.CMU = R.cmu_dict(); A.CMU.setdefault('cuz', [['K','AH0','Z']])
mel = [m-24 for r in vic[1:9] for m in r[3]]
R.REST_S = 0.15
model = A.whisper.load_model('small.en')
N = 6
tot_mean = tot_best = tot_words = 0
for clip, bar in verse.LINES:
    text = verse.clean(lyr[clip]); ref = A.words(text)
    n = sum(R.is_vowel(p) for p in R.line_to_phones(text, A.CMU))
    notes = verse.fit(verse.notes_for(mel[bar*16:(bar+2)*16]), n)
    errs = []
    for t in range(N):
        pcm, _, _ = R.render(R.cache_dir(), text, notes, t, A.CMU)
        x = pcm.astype(np.float32)/32768
        x16 = np.interp(np.arange(0, len(x), R.SR/16000), np.arange(len(x)), x).astype(np.float32)
        e, nw = A.wer(ref, A.words(model.transcribe(x16, language='en', fp16=False, temperature=0.0, condition_on_previous_text=False)['text']))
        errs.append(e)
    print(f'{clip}: per-take errors {errs} of {nw} words; mean {np.mean(errs)/nw:.0%}, best-of-{N} {min(errs)/nw:.0%}, best-of-3 (first 3) {min(errs[:3])/nw:.0%}')
    tot_mean += np.mean(errs); tot_best += min(errs); tot_words += nw
print(f'verse: mean take {tot_mean/tot_words:.0%} misheard, best-of-{N} {tot_best/tot_words:.0%}')

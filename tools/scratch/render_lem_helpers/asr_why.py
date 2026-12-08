"""Scratch: which kinds of words get misheard (categories only; no lyric text printed)."""
import sys, os, json
import numpy as np
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
import asr_score as A
R, verse = A.R, A.verse
vic = json.load(open(A.D+'data_victory.json')); lyr = json.load(open(A.D+'data_lyrics.json'))['victory_vocals']
A.CMU = R.cmu_dict(); A.CMU.setdefault('cuz', [['K','AH0','Z']])
mel = [m-24 for r in vic[1:9] for m in r[3]]
R.REST_S = 0.15
cap = []
orig = R.fit_durations
R.fit_durations = lambda p, g, w: (lambda o: (cap.append((np.asarray(p, float), np.asarray(g), o)), o)[1])(orig(p, g, w))
model = A.whisper.load_model('small.en')

def align(ref, hyp):
    d = np.zeros((len(ref)+1, len(hyp)+1), int); d[:, 0] = range(len(ref)+1); d[0, :] = range(len(hyp)+1)
    for i in range(1, len(ref)+1):
        for j in range(1, len(hyp)+1):
            d[i, j] = min(d[i-1, j]+1, d[i, j-1]+1, d[i-1, j-1]+(ref[i-1] != hyp[j-1]))
    ok = [False]*len(ref); i, j = len(ref), len(hyp)
    while i > 0 and j > 0:
        if d[i, j] == d[i-1, j-1] + (ref[i-1] != hyp[j-1]):
            ok[i-1] = ref[i-1] == hyp[j-1]; i, j = i-1, j-1
        elif d[i, j] == d[i-1, j]+1: i -= 1
        else: j -= 1
    return ok

stats = {}
def add(k, good): s = stats.setdefault(k, [0, 0]); s[0] += (not good); s[1] += 1
g0 = []
for clip, bar in verse.LINES:
    text = verse.clean(lyr[clip]); ref = A.words(text)
    n = sum(R.is_vowel(p) for p in R.line_to_phones(text, A.CMU))
    notes = verse.fit(verse.notes_for(mel[bar*16:(bar+2)*16]), n)
    names, group = R.group_phones(R.line_to_phones(text, A.CMU), len(notes))
    for t in range(4):
        pcm, _, _ = R.render(R.cache_dir(), text, notes, t, A.CMU)
        pred, grp, out = cap[-1]
        for i, nm in enumerate(names):
            if grp[i] == 0 and nm != 'SP': g0.append(out[i] / max(pred[i], 1e-3))
        x = pcm.astype(np.float32)/32768
        x16 = np.interp(np.arange(0, len(x), R.SR/16000), np.arange(len(x)), x).astype(np.float32)
        hyp = A.words(model.transcribe(x16, language='en', fp16=False, temperature=0.0, condition_on_previous_text=False)['text'])
        for k, good in enumerate(align(ref, hyp)):
            add('first word of line' if k == 0 else 'later word', good)
            add('short word (<=3 letters)' if len(ref[k]) <= 3 else 'longer word', good)
            add('last word of line' if k == len(ref)-1 else 'not last', good)
for k, (bad, tot) in stats.items():
    print(f'{k:26s} misheard {bad:3d}/{tot:3d} = {bad/tot:.0%}')
print('leading consonants (inside the 0.15 s rest): fitted/predicted median %.2f, min %.2f' % (np.median(g0), np.min(g0)))

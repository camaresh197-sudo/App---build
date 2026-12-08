"""Scratch: speed vs quality of step counts and Whisper scoring model (numbers only)."""
import sys, json, time
import numpy as np
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
import asr_score as A
R, verse = A.R, A.verse
vic = json.load(open(A.D+'data_victory.json')); lyr = json.load(open(A.D+'data_lyrics.json'))['victory_vocals']
cmu = R.cmu_dict(); cmu.setdefault('cuz', [['K','AH0','Z']])
mel = [m-24 for r in vic[1:9] for m in r[3]]
R.REST_S = 0.15
lines = []
for clip, bar in verse.LINES:
    text = verse.clean(lyr[clip]); n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
    lines.append((text, verse.fit(verse.notes_for(mel[bar*16:(bar+2)*16]), n)))
small = A.whisper.load_model('small.en'); base = A.whisper.load_model('base.en')
def hyp(model, pcm):
    x = pcm.astype(np.float32)/32768
    x16 = np.interp(np.arange(0, len(x), R.SR/16000), np.arange(len(x)), x).astype(np.float32)
    return A.words(model.transcribe(x16, language='en', fp16=False, temperature=0.0, condition_on_previous_text=False)['text'])
def periodicity(pcm):
    x = pcm.astype(np.float64)/32768; sr = R.SR; n, hop = 2048, 512
    fr = [x[i:i+n] for i in range(0, len(x)-n, hop)]; rms = np.array([np.sqrt(np.mean(f**2)) for f in fr]); thr = 0.25*rms.max()
    v = []
    for f, r in zip(fr, rms):
        if r < thr: continue
        g = f-f.mean(); ac = np.correlate(g, g, 'full')[n-1:]; v.append(ac[int(sr/600):int(sr/60)].max()/ac[0])
    return np.mean(v)
TAKES = 5
for vs, as_ in [(20, 20), (10, 20), (20, 10), (10, 10), (5, 10)]:
    R.VARIANCE_STEPS, R.ACOUSTIC_STEPS = vs, as_
    errs = words = 0; rt = 0.0; per = []; pick_small = pick_base = 0
    for text, notes in lines:
        ref = A.words(text); sc_small, sc_base = [], []
        for t in range(TAKES):
            t0 = time.perf_counter(); pcm, _, _ = R.render(R.cache_dir(), text, notes, t, cmu); rt += time.perf_counter()-t0
            e, nw = A.wer(ref, hyp(small, pcm)); errs += e; words += nw; per.append(periodicity(pcm)); sc_small.append(e)
            if (vs, as_) == (20, 20): sc_base.append(A.wer(ref, hyp(base, pcm))[0])
        if sc_base:
            pick_small += min(sc_small); pick_base += sc_small[int(np.argmin(sc_base))]
    print(f'variance {vs:2d} / acoustic {as_:2d} steps: {rt/(len(lines)*TAKES):.2f}s per take, misheard {errs/words:5.1%}, periodicity {np.mean(per):.3f}', flush=True)
    if (vs, as_) == (20, 20):
        tw = sum(len(A.words(t)) for t, _ in lines)
        print(f'  best-of-{TAKES} chosen by small.en: {pick_small/tw:.1%} misheard; chosen by base.en: {pick_base/tw:.1%} (both judged by small.en)', flush=True)
pcm, _, _ = R.render(R.cache_dir(), lines[0][0], lines[0][1], 0, cmu)
for name, m in [('small.en', small), ('base.en', base)]:
    t0 = time.perf_counter(); [hyp(m, pcm) for _ in range(3)]; print(f'{name} scoring {(time.perf_counter()-t0)/3:.2f}s per take')

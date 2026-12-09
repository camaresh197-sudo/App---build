"""Whisper (with the lyric's names as a hint) words recognised per line wav. Usage: asr_lines.py DIR CLIP..."""
import sys, os, re, json, numpy as np, librosa
sys.path.insert(0, "/home/user/App---build/tools/scratch/render_lem_helpers")
import verse
R = verse.R
lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
clips = sys.argv[2:]
names = sorted({w for c in clips for i, w in enumerate(re.sub(r"[^A-Za-z' ]+", " ", lyr[c]).split()) if i > 0 and w[0].isupper()})
asr = R._asr(); tot = ok = 0
for c in clips:
    y, _ = librosa.load(os.path.join(sys.argv[1], c + ".wav"), sr=16000)
    hyp = R.clean_words(asr.transcribe(y.astype(np.float32), language="en", fp16=False, temperature=0.0, condition_on_previous_text=False, initial_prompt=" ".join(names))["text"])
    ref = R.clean_words(verse.clean(lyr[c]))
    d = np.zeros((len(ref)+1, len(hyp)+1), int); d[:,0] = range(len(ref)+1); d[0,:] = range(len(hyp)+1)
    for i in range(1, len(ref)+1):
        for j in range(1, len(hyp)+1):
            d[i,j] = min(d[i-1,j]+1, d[i,j-1]+1, d[i-1,j-1]+(ref[i-1] != hyp[j-1]))
    e = min(int(d[-1,-1]), len(ref)); tot += len(ref); ok += len(ref) - e
    print(c, f"{len(ref)-e}/{len(ref)}", end="  ", flush=True)
print(f"\ntotal {ok}/{tot}")

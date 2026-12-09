"""Pitch bends vs the written notes for A0,E0,E3 renders on the game clock. Usage: bends.py SHIFT name=file ..."""
import sys, json, numpy as np, librosa
sys.path.insert(0, "/home/user/App---build/tools/scratch/render_lem_helpers")
import verse
R = verse.R
vic = json.load(open(verse.D + "data_victory.json")); lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K","AH0","Z"]]); cmu.setdefault("hes", [["HH","IY1","Z"]])
rt = lambda row: 0.08 + sum(8 if int(vic[i][17]) == 1 else 16 for i in range(row)) * verse.VE
shift = int(sys.argv[1])
for arg in sys.argv[2:]:
    name, f = arg.split("=")
    y, sr = librosa.load(f, sr=16000)
    f0, vf, _ = librosa.pyin(y, fmin=50, fmax=400, sr=sr, frame_length=1024, hop_length=160)
    m = 69 + 12*np.log2(f0/440); t = np.arange(len(m))*160/sr
    off, worst = [], []
    for clip, row in [("A0", 1), ("E0", 10), ("E3", 16)]:
        text = verse.clean(lyr[clip]); n = sum(R.is_vowel(p) for p in R.line_to_phones(text, cmu))
        mel = [x for r in vic[row:row+2] for x in r[3]]
        t0 = rt(row)
        for k, (a, d) in enumerate(verse.fit(verse.notes_for(mel), n)):
            w = (t > t0 + 0.1) & (t < t0 + d) & np.isfinite(m)
            if w.sum() > 3:
                dv = m[w] - (a + shift); off.append(dv)
                worst.append((float(np.max(np.abs(dv))), f"{clip}#{k}"))
            t0 += d
    o = np.abs(np.concatenate(off))
    worst.sort(reverse=True)
    print(f"{name:4s} median |off| {np.median(o):.2f} st, frames >1 st off {np.mean(o > 1)*100:4.1f}%, >2 st {np.mean(o > 2)*100:4.1f}%, worst {[(round(a,1), w) for a, w in worst[:4]]}")

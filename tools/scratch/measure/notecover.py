"""Per written note: share of the note's span that is sung (loud, 100-4000 Hz band within 25 dB of the line peak), game clip
vs render, plus each line's sung start and end. Usage: notecover.py RENDER.wav SHIFT CLIP...  No lyric text printed."""
import sys, json, numpy as np, librosa
sys.path.insert(0, "/home/user/App---build/tools/scratch/render_lem_helpers")
import verse
R = verse.R
G = "/home/user/App---build/godot/hula/"
vic = json.load(open(verse.D + "data_victory.json")); lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
vox = json.load(open(G + "data/data_vox.json"))
cmu = R.cmu_dict(); cmu.setdefault("cuz", [["K","AH0","Z"]]); cmu.setdefault("hes", [["HH","IY1","Z"]])
rows = {"A0": 1, "A2": 3, "A4": 5, "A6": 7, "E0": 10, "E1": 12, "E2": 14, "E3": 16, "C0": 19, "C2": 21, "C4": 23, "C6": 25}
rt = lambda row: 0.08 + sum(8 if int(vic[i][17]) == 1 else 16 for i in range(row)) * verse.VE
SR, HOP = 16000, 160
def env(y):
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=HOP)) ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=1024)
    e = 10 * np.log10(S[(f > 100) & (f < 4000)].sum(0) + 1e-10)
    return e - e.max()
ren, _ = librosa.load(sys.argv[1], sr=SR)
cg, cr, ends = [], [], []
for clip in sys.argv[3:]:
    t0 = rt(rows[clip]); lead = vox[clip][1]
    g, _ = librosa.load(G + f"audio/vox/{clip}.ogg", sr=SR)
    eg = env(g); tg = np.arange(len(eg)) * HOP / SR - lead
    a = int((t0 - lead) * SR); b = int((t0 + 2 * 16 * verse.VE - lead) * SR)  # stop before the next line's lead-in
    er = env(ren[a:b]); tr = np.arange(len(er)) * HOP / SR - lead
    n = sum(R.is_vowel(p) for p in R.line_to_phones(verse.clean(lyr[clip]), cmu))
    mel = [m for r in vic[rows[clip]:rows[clip] + 2] for m in r[3]]
    notes = verse.fit(verse.notes_for(mel), n)
    on = np.cumsum([0] + [d for _, d in notes])
    row = []
    for k in range(n):
        wg = (tg >= on[k]) & (tg < on[k + 1]); wr = (tr >= on[k]) & (tr < on[k + 1])
        pg = float(np.mean(eg[wg] > -25)); pr = float(np.mean(er[wr] > -25))
        cg.append(pg); cr.append(pr); row.append(f"n{k} {on[k+1]-on[k]:.2f}s game {pg*100:3.0f}% render {pr*100:3.0f}%")
    sg = tg[eg > -25]; sr_ = tr[er > -25]
    ends.append((sg[0], sg[-1], sr_[0], sr_[-1]))
    print(f"{clip}: sung from {sg[0]:+.2f} to {sg[-1]:.2f}s (game) vs {sr_[0]:+.2f} to {sr_[-1]:.2f}s (render); notes end {on[-1]:.2f}s")
    print("   " + " | ".join(row))
cg, cr = np.array(cg), np.array(cr); E = np.array(ends)
print(f"\nnotes {len(cg)}: sung share game {cg.mean()*100:.0f}% vs render {cr.mean()*100:.0f}%; per-note |diff| median {np.median(np.abs(cr-cg))*100:.0f} pts; "
      f"line start render-game {np.mean(E[:,2]-E[:,0]):+.2f}s, line end render-game {np.mean(E[:,3]-E[:,1]):+.2f}s")

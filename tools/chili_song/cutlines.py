"""The song in single lines for the user to approve: python3 cutlines.py SONG.wav OUTDIR FIRST LAST   (two beats before, two after; line numbers follow the song)"""
import sys, re, subprocess, soundfile as sf, numpy as np, singer_v5 as S
B = 60 / 128; AT = dict(intro=0, chorus=4, verse=12, poke=20, drop=28, ballad=36, awkward=44, build=46, final=50, outro=58); T = lambda b: b * 4 * B
y, sr = sf.read(sys.argv[1]); a, z = int(sys.argv[3]), int(sys.argv[4])
for i, (n, sec, bar) in list(enumerate(S.WHERE, 1))[a - 1:z]:
    N = [x for x in S.notes(n) if x[0]]; t = T(AT[sec] + bar) - S.LEAD; s, e = max(0, t + N[0][1] - 2 * B), t + N[-1][1] + N[-1][2] + 2 * B; x = y[int(s * sr):int(e * sr)].copy(); f = int(.03 * sr); g = int(.25 * sr); x[:f] *= np.linspace(0, 1, f)[:, None]; x[-g:] *= np.linspace(1, 0, g)[:, None]
    p = f"{sys.argv[2]}/{i:02d}_{re.sub('[^A-Za-z]+', '_', S.LINES[n][0]).strip('_')}.mp3"; subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-", "-b:a", "256k", p], input=x.astype("<f4").tobytes(), check=True); print(i, S.LINES[n][0], "%.1f-%.1f s" % (s, e), p)

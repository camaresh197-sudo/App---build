"""Prep the anthem level's audio: announcer PA line, Trump's "Make America great again and fuck the fake news!"
line (+ mouth envelope), song copy. Reads temp/opencode/anthem_voice/{a1..a4,thanks_0}.wav + preview/trump_full_anthem.wav;
writes temp/opencode/anthem_voice/{announce,thanks,song,gunshot}.wav + thanks_env.json + meta.json."""
import os, json, numpy as np, soundfile as sf, scipy.signal as ss

T = os.path.join(os.environ["TEMP"], "opencode")
V = os.path.join(T, "anthem_voice")
GB = r"C:\Users\Camden\Documents\Default Project\godot-build"
SR = 24000


def load(name, root=V):
    y, sr = sf.read(os.path.join(root, name))
    if y.ndim > 1: y = y.mean(axis=1)
    y = y.astype(np.float64)
    if sr != SR:
        y = ss.resample_poly(y, SR, sr)
    return y


def trim(y, thr_db=-42.0, pad=0.03):
    e = np.abs(y); pk = e.max() + 1e-9; thr = pk * 10 ** (thr_db / 20.0)
    nz = np.nonzero(e > thr)[0]
    if len(nz) == 0: return y
    a = max(0, nz[0] - int(pad * SR)); b = min(len(y), nz[-1] + int(0.10 * SR))
    out = y[a:b].copy()
    f = int(0.008 * SR); out[:f] *= np.linspace(0, 1, f); out[-f:] *= np.linspace(1, 0, f)
    return out


def rms(y):
    return float(np.sqrt(np.mean(y ** 2) + 1e-12))


# ---------------- announcer: 4 phrases with dramatic pauses + arena PA echo
phr = [trim(load(f"a{i}.wav")) for i in (1, 2, 3, 4)]
gaps = [0.55, 0.42, 0.50]
parts = [phr[0]]
for i, g in enumerate(gaps):
    parts.append(np.zeros(int(g * SR))); parts.append(phr[i + 1])
ann = np.concatenate(parts)
# level: match active RMS to a strong PA voice
ann *= 0.16 / max(rms(ann), 1e-6)
# PA slap echo: two decaying delayed copies (0.13s, 0.27s) band-limited
echo = np.zeros(len(ann) + int(0.9 * SR))
echo[:len(ann)] += ann
for dly, g, lo, hi in ((0.14, 0.30, 300, 3500), (0.31, 0.16, 250, 2800), (0.52, 0.08, 200, 2200)):
    d = int(dly * SR)
    tap = ss.sosfilt(ss.butter(2, [lo, hi], btype="band", fs=SR, output="sos"), ann)
    echo[d:d + len(ann)] += tap * g
# gentle PA colour: bandpass 130..7000 and presence lift, soft knee
echo = ss.sosfilt(ss.butter(2, [110, 7500], btype="band", fs=SR, output="sos"), echo)
hp = ss.sosfilt(ss.butter(2, 2400, btype="high", fs=SR, output="sos"), echo)
echo = echo + 0.25 * hp
echo = np.tanh(echo * 1.6) / np.tanh(1.6)
echo = echo / (np.abs(echo).max() + 1e-9) * 0.94
f = int(0.5 * SR); echo[-f:] *= np.linspace(1, 0, f) ** 1.3
sf.write(os.path.join(V, "announce.wav"), echo.astype(np.float32), SR, subtype="PCM_16")
print("announce", round(len(echo) / SR, 2), "s  phrases", [round(len(p) / SR, 2) for p in phr])

# ---------------- "Make America great again and fuck the fake news!" (Trump XTTS)
th = trim(load("thanks_0.wav"), thr_db=-40.0, pad=0.035)
th *= 0.80 / max(rms(th), 1e-6) * 0.55
th = th / (np.abs(th).max() + 1e-9) * 0.94
f = int(0.03 * SR); th[:f] *= np.linspace(0, 1, f); th[-f:] *= np.linspace(1, 0, f)
sf.write(os.path.join(V, "thanks.wav"), th.astype(np.float32), SR, subtype="PCM_16")
dur_t = len(th) / SR
# mouth openness envelope at 24 fps (rms in 40 ms window, normalised to 95th percentile)
FPS = 24
nf = int(round(dur_t * FPS)) + 1
win = int(0.04 * SR)
env = []
for i in range(nf):
    c = int(i / FPS * SR); a = max(0, c - win // 2); b = min(len(th), c + win // 2)
    env.append(float(np.sqrt(np.mean(th[a:b] ** 2))) if b > a else 0.0)
env = np.array(env); ref = np.percentile(env[env > 0.005], 92) if np.any(env > 0.005) else 1.0
env = np.clip((env - 0.05 * ref) / (0.95 * ref), 0.0, 1.0)
# smooth a touch
k = np.array([0.25, 0.5, 0.25]); env = np.convolve(env, k, mode="same")
json.dump({"dur": dur_t, "fps": FPS, "env": [round(float(v), 3) for v in env]}, open(os.path.join(V, "thanks_env.json"), "w"))
print("thanks", round(dur_t, 2), "s  env max", round(float(env.max()), 2), "mean", round(float(env.mean()), 2))

# ---------------- song (full anthem, contains ear shot + 'Fuck you. You missed.') copy
song, sr = sf.read(os.path.join(GB, "preview", "trump_full_anthem.wav"))
if song.ndim > 1: song = song.mean(axis=1)
assert sr == SR
sf.write(os.path.join(V, "song.wav"), song.astype(np.float32), SR, subtype="PCM_16")
print("song", round(len(song) / SR, 2), "s")

# ---------------- gunshot for the face-shot outcome (reuse the made sfx, normalise)
g = load("sfx_gunshot.wav", T)
g = g / (np.abs(g).max() + 1e-9) * 0.95
sf.write(os.path.join(V, "gunshot.wav"), g.astype(np.float32), SR, subtype="PCM_16")
print("gunshot", round(len(g) / SR, 2), "s")

json.dump({"announce": round(len(echo) / SR, 3), "thanks": round(dur_t, 3), "song": round(len(song) / SR, 3),
           "ear_shot": 17.443, "pause_at": 22.04, "l3_start": 22.063, "song_end": 78.74}, open(os.path.join(V, "meta.json"), "w"), indent=1)
print("meta written")

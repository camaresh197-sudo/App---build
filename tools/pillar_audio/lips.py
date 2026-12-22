"""Mouth tracks for the pillar cutscene from the vocal takes themselves -> godot/hula/data/data_pillar_lips.json.
Per line: song time, and at 30 fps how open (o, voiced loudness) and how round (r, 0 = "ee", 1 = "oh/oo") the mouth is.
Usage: python3 lips.py --work WORK   (same WORK as build_songs.py; run it after the takes change)"""
import argparse, json, os
import numpy as np, soundfile as sf
import build_songs as B
from scipy.signal import butter, sosfiltfilt
ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); W = ap.parse_args().work
FPS = 30
bar = lambda b, bt=0.0: B.T0 + b * B.BAR_S + bt * B.BEAT
J, S = [], []
J.append(("a1_v5", 14.6))
J += [(v, B.sec_t(s, h)) for (s, h), v in B.LINES.items()]
J += [("ts3_%d" % (k + 1), bar(16 + 2 * k)) for k in range(4)]
J += [("go3", bar(b)) for b in (24, 26, 28, 30, 64, 66, 68)] + [("go1", bar(30) + 1.30), ("off_stage", bar(64, B.OFF_STAGE_AT))]
S += [(sid, bar(b)) for b, sid, _t, _d in B.HERO_LINES] + [("die_idol", bar(68) + B.DIE_IDOL_AT), ("my_ass", bar(64, B.MY_ASS_AT))]
def track(p):
    y, sr = sf.read(p); y = y.mean(1) if y.ndim > 1 else y
    lo = sosfiltfilt(butter(4, [180, 1000], "band", fs=sr, output="sos"), y); hi = sosfiltfilt(butter(4, [1400, 3200], "band", fs=sr, output="sos"), y)
    n = int(len(y) / sr * FPS) + 2; h = sr // FPS; o, r = [], []
    e = lambda x, i: float(np.sqrt(np.mean(x[max(0, i * h - h // 2):i * h + h] ** 2) + 1e-12))
    A = np.array([e(lo, i) if i * h < len(y) else 1e-6 for i in range(n)]); H = np.array([e(hi, i) if i * h < len(y) else 1e-6 for i in range(n)])
    A2 = (A + 0.7 * H); A2 /= np.percentile(A2, 92)
    o = np.clip((A2 - 0.12) / 0.75, 0, 1) ** 0.75
    q = 20 * np.log10(H / A); m = np.median(q[o > 0.3]) if (o > 0.3).any() else 0
    r = np.clip(0.4 - (q - m) / 14.0, 0, 1)
    o[0] = o[-1] = 0
    return [round(float(x), 2) for x in o], [round(float(x), 2) for x in np.convolve(r, [.25, .5, .25], "same")]
out = {}
for who, L, d in (("jeff", J, "soulx8/out"), ("suit", S, "suit_song")):
    out[who] = []
    for n, t in sorted(L, key=lambda q: q[1]):
        o, r = track(os.path.join(W, d, n + ".wav")); out[who].append({"id": n, "t": round(t, 3), "o": o, "r": r})
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "godot", "hula", "data", "data_pillar_lips.json"), "w"), separators=(",", ":"))
print({k: len(v) for k, v in out.items()}, [(x["id"], x["t"]) for x in out["suit"]])

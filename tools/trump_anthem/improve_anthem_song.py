"""Improve the rendered anthem vocal (preview/trump_full_anthem.wav -> godot/hula/audio/anthem/song.wav):

1. Score-anchored pitch stabilization (WORLD vocoder, singing lines only; the ear gunshot, interlude and spoken
   "Fuck you! You missed!" stay untouched): the SoulX take sings the target melody but drifts/flat-lines and has
   wild runs; stable notes are anchored to the scored pitch (preserving their vibrato), moderately and wildly wobbly
   notes have their pitch deviation squeezed toward the score (40% / 80%). Per line the resynthesised signal is
   RMS-matched so his level is unchanged.
2. Vocal tone chain: 72 Hz high-pass, -3 dB mud cut at 300 Hz, presence lift at 1.6 kHz (+2.5 dB) and 3.1 kHz
   (+5.2 dB), air shelf +4.5 dB above 5.6 kHz, dynamic de-esser on the sibilance band (5.5 kHz+, up to 6 dB) and a
   gentle 2.1:1 compressor on the sung lines only (gunshot/speech are not compressed). Final RMS matches the raw
   song; peaks are soft-limited under 0.95.

Run: python tools/trump_anthem/improve_anthem_song.py [input.wav] [output.wav]
"""
import os, sys, json, time, numpy as np, soundfile as sf, pyworld as pw, scipy.signal as ss

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SR = 24000
IN_DEFAULT = os.path.join(REPO, "preview", "trump_full_anthem.wav")
OUT_DEFAULT = os.path.join(REPO, "godot", "hula", "audio", "anthem", "song.wav")
INP = sys.argv[1] if len(sys.argv) > 1 else IN_DEFAULT
OUT = sys.argv[2] if len(sys.argv) > 2 else OUT_DEFAULT

# (index, start ms, end ms, [midi pitches], [note durations s]) - the sung score's notes/timing (same data as the
# bed player's gen_anthem_bed.py, from the SoulX target)
SEGS = [
    ("L1_1", 150, 4436, [50, 47, 43, 47, 50, 55, 55], [0.5357, 0.1786, 0.7143, 0.7143, 0.7143, 0.7143, 0.7142]),
    ("L1_2", 4436, 8721, [59, 57, 55, 47, 49, 50], [0.5357, 0.1786, 0.7143, 0.7143, 0.7143, 1.4285]),
    ("L2_1", 8841, 13127, [50, 50, 59, 57, 55, 54], [0.3571, 0.3571, 1.0714, 0.3571, 0.7143, 1.4287]),
    ("L2_2", 13127, 17413, [52, 54, 55, 55, 50, 47, 43], [0.3571, 0.3571, 0.7143, 0.7143, 0.7143, 0.7143, 0.7143]),
    ("L3_1", 22063, 26349, [50, 47, 43, 47, 50, 55], [0.5357, 0.1786, 0.7143, 0.7143, 0.7143, 1.4285]),
    ("L3_2", 26349, 30634, [59, 57, 55, 47, 49, 50], [0.5357, 0.1786, 0.7143, 0.7143, 0.7143, 1.4285]),
    ("L4_1", 30754, 35040, [50, 50, 59, 57, 55, 54], [0.3571, 0.3571, 1.0714, 0.3571, 0.7143, 1.4287]),
    ("L4_2", 35040, 39326, [52, 54, 55, 55, 50, 47, 43], [0.3571, 0.3571, 0.7143, 0.7143, 0.7143, 0.7143, 0.7143]),
    ("L5_1", 39446, 43731, [59, 59, 59, 60, 62, 62], [0.3571, 0.3571, 0.7143, 0.7143, 0.7143, 1.4286]),
    ("L5_2", 43731, 48017, [60, 59, 57, 59, 60, 60], [0.3571, 0.3571, 0.7143, 0.7143, 0.7143, 1.4286]),
    ("L6_1", 48137, 52423, [60, 60, 59, 57, 55, 54, 54], [0.3571, 0.3571, 1.0714, 0.3571, 0.7143, 0.7143, 0.7144]),
    ("L6_2", 52423, 56709, [52, 54, 55, 47, 49, 50], [0.3571, 0.3571, 0.7143, 0.7143, 0.7143, 1.4286]),
    ("L7_1", 56829, 61329, [50, 50, 55, 55, 55, 54, 52, 52], [0.375, 0.375, 0.75, 0.75, 0.375, 0.375, 0.75, 0.75]),
    ("L7_2", 61329, 66579, [52, 57, 60, 59, 57, 55, 55, 54], [0.75, 0.75, 0.375, 0.375, 0.375, 0.375, 0.75, 1.5]),
    ("L8_1", 66699, 69879, [50, 50, 55, 57, 59, 60], [0.3975, 0.3975, 1.1925, 0.3975, 0.3975, 0.3975]),
    ("L8_2", 69879, 74649, [62, 55, 57, 59, 60, 57], [1.59, 0.3975, 0.3975, 1.1925, 0.3975, 0.795]),
    ("L8_3", 74649, 77239, [55], [2.59]),
]


def hz(m): return 440.0 * 2.0 ** ((m - 69) / 12.0)


def biquad_peak(x, f, gain_db, Q):
    A = 10 ** (gain_db / 40.0); w0 = 2 * np.pi * f / SR; alpha = np.sin(w0) / (2 * Q); cw = np.cos(w0)
    b = np.array([1 + alpha * A, -2 * cw, 1 - alpha * A]); a = np.array([1 + alpha / A, -2 * cw, 1 - alpha / A])
    return ss.lfilter(b / a[0], a / a[0], x)


def biquad_highshelf(x, f, gain_db, S=0.8):
    A = 10 ** (gain_db / 40.0); w0 = 2 * np.pi * f / SR; cw = np.cos(w0); sw = np.sin(w0)
    alpha = sw / 2.0 * np.sqrt((A + 1 / A) * (1 / S - 1) + 2)
    b0 = A * ((A + 1) + (A - 1) * cw + 2 * np.sqrt(A) * alpha)
    b1 = -2 * A * ((A - 1) + (A + 1) * cw)
    b2 = A * ((A + 1) + (A - 1) * cw - 2 * np.sqrt(A) * alpha)
    a0 = (A + 1) - (A - 1) * cw + 2 * np.sqrt(A) * alpha
    a1 = 2 * ((A - 1) - (A + 1) * cw)
    a2 = (A + 1) - (A - 1) * cw - 2 * np.sqrt(A) * alpha
    return ss.lfilter(np.array([b0, b1, b2]) / a0, np.array([a0, a1, a2]) / a0, x)


def smooth(arr, ms):
    kk = np.hanning(int(ms * SR / 1000.0 / 5.0) | 1); kk /= kk.sum()
    return np.convolve(arr, kk, mode="same")


def env_follow(x, att_ms, rel_ms):
    att = np.exp(-1.0 / (att_ms / 1000.0 * SR)); rel = np.exp(-1.0 / (rel_ms / 1000.0 * SR))
    out = np.zeros(len(x)); e = 0.0; ax = np.abs(x)
    for i in range(len(x)):
        a = ax[i]
        e = att * e + (1 - att) * a if a > e else rel * e + (1 - rel) * a
        out[i] = e
    return out


def bands(sig):
    fr, psd = ss.welch(sig, SR, nperseg=4096); tot = np.trapezoid(psd, fr); o = []
    for lo, hi in [(20, 80), (80, 200), (200, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 12000)]:
        m = (fr >= lo) & (fr < hi); o.append(round(float(10 * np.log10(np.trapezoid(psd[m], fr[m]) / tot + 1e-12)), 1))
    return o


def main():
    t0 = time.time()
    y, sr = sf.read(INP)
    if y.ndim > 1: y = y.mean(1)
    y = y.astype(np.float64); assert sr == SR, sr
    orig = y.copy(); N = len(y)
    print("input", os.path.basename(INP), round(N / SR, 2), "s peak", round(float(np.abs(y).max()), 3), "rms", round(float(np.sqrt(np.mean(y ** 2))), 4))
    notes = []; lines = {}
    for idx, t0ms, t1ms, ps, ds in SEGS:
        tt = t0ms / 1000.0; line = idx.split("_")[0]
        lines.setdefault(line, [tt, tt]); lines[line][1] = t1ms / 1000.0
        for k, (p, d) in enumerate(zip(ps, ds)):
            notes.append({"line": line, "a": tt, "b": tt + d, "p": p, "idx": idx, "k": k}); tt += d

    # ---------------- 1) WORLD pitch stabilization on the singing lines
    f0, t = pw.harvest(y, SR, f0_floor=70.0, f0_ceil=500.0, frame_period=5.0)
    sp = pw.cheaptrick(y, f0, t, SR)
    ap = pw.d4c(y, f0, t, SR)
    for n in notes:
        a, b, p = n["a"], n["b"], n["p"]; d = b - a
        m = (t >= a + 0.08 * d) & (t < a + 0.82 * d) & (f0 > 0)
        if m.sum() >= 4:
            e = 1200 * np.log2(f0[m] / hz(p))
            n["med"] = float(np.median(e)); n["iqr"] = float(np.percentile(e, 75) - np.percentile(e, 25)); n["cnt"] = int(m.sum())
        else:
            n["med"] = None; n["iqr"] = None; n["cnt"] = int(m.sum())
    line_bias = {}
    for line in lines:
        es = [n["med"] for n in notes if n["line"] == line and n["med"] is not None and n["iqr"] < 130 and abs(n["med"]) <= 90]
        line_bias[line] = float(np.clip(np.median(es) if es else 0.0, -45.0, 45.0)) if es else 0.0
    nt = len(t); c_arr = np.zeros(nt); k_arr = np.zeros(nt)
    for n in notes:
        lb = line_bias[n["line"]]; med = n["med"]; iqr = n["iqr"]; cnt = n["cnt"]
        if med is None or cnt < 4 or iqr is None:
            c = -0.5 * lb; k = 0.0
        elif iqr < 130.0 and abs(med) <= 100.0:
            c = float(np.clip(-0.88 * lb - 0.80 * (med - lb), -110.0, 110.0)); k = 0.0
        elif iqr < 260.0 and abs(med) <= 140.0:
            c = float(np.clip(-0.80 * lb - 0.55 * (med - lb), -100.0, 100.0)); k = 0.40
        else:
            c = -0.80 * lb; k = 0.80
        n["c"] = c; n["k"] = k
        m = (t >= n["a"]) & (t < n["b"]); c_arr[m] = c; k_arr[m] = k
    c_s = smooth(c_arr, 30.0); k_s = smooth(k_arr, 30.0)
    mask_t = np.zeros(nt)
    for line, (la, lb) in lines.items():
        mask_t[(t >= la - 0.02) & (t <= lb + 0.025)] = 1.0
    mask_t = smooth(mask_t, 20.0)
    tgt = np.zeros(nt)
    for n in notes:
        tgt[(t >= n["a"]) & (t < n["b"])] = hz(n["p"])
    v = (f0 > 0) & (tgt > 0) & (mask_t > 0.01)
    dev = np.zeros(nt); dev[v] = 1200 * np.log2(f0[v] / tgt[v])
    delta_raw = np.zeros(nt)
    delta_raw[v] = c_s[v] * (1 - k_s[v]) - k_s[v] * dev[v]
    delta = smooth(delta_raw, 24.0) * mask_t
    f0m = f0.copy()
    vv = f0 > 0
    f0m[vv] *= 2 ** (delta[vv] / 1200.0)
    f0m[mask_t <= 0.01] = f0[mask_t <= 0.01]
    print("pitch: notes", len(notes), "tamed runs", sum(1 for n in notes if n["k"] > 0), "delta cents p1/p50/p99",
          [round(float(np.percentile(delta[v], q)), 1) for q in (1, 50, 99)])
    y_w = pw.synthesize(f0m, sp, ap, SR, frame_period=5.0)
    tuned = orig.copy(); xf = int(0.015 * SR)
    for line, (la, lb) in lines.items():
        a = max(0, int((la - 0.02) * SR)); b = min(N, int((lb + 0.022) * SR)); wn = min(len(y_w), b) - a
        seg_o = orig[a:a + wn]; seg_w = y_w[a:a + wn].copy()
        r_o = np.sqrt(np.mean(seg_o ** 2) + 1e-12); r_w = np.sqrt(np.mean(seg_w ** 2) + 1e-12)
        seg_w *= min(2.5, r_o / r_w) * 1.04
        w = np.ones(wn); fi = min(xf, wn // 2); w[:fi] = np.linspace(0, 1, fi); w[-fi:] = np.linspace(1, 0, fi)
        tuned[a:a + wn] = seg_o * (1 - w) + seg_w * w

    # ---------------- 2) tone chain
    x = ss.sosfilt(ss.butter(2, 72.0, "highpass", fs=SR, output="sos"), tuned)
    x = biquad_peak(x, 300.0, -3.0, 0.9)
    x = biquad_peak(x, 1600.0, 2.5, 1.1)
    x = biquad_peak(x, 3100.0, 5.2, 1.0)
    x = biquad_highshelf(x, 5600.0, 4.5, 0.8)
    samp = np.arange(N) / SR
    voice_m = np.zeros(N)
    for line, (la, lb) in lines.items():
        voice_m[(samp >= la - 0.02) & (samp <= lb + 0.05)] = 1.0
    vm = np.convolve(voice_m, np.hanning(int(0.03 * SR)) / np.hanning(int(0.03 * SR)).sum(), mode="same")
    sel = voice_m > 0.5
    # de-esser on the sung sibilance band
    hi = ss.sosfilt(ss.butter(2, 5500.0, "highpass", fs=SR, output="sos"), x); lo = x - hi
    env_hi = env_follow(hi, 1.5, 45.0)
    red_db = np.clip((20 * np.log10(env_hi + 1e-9) + 31.0) * 0.65, 0.0, 6.0) * vm
    x = lo + hi * 10 ** (-red_db / 20.0)
    # gentle compressor on sung lines only (not the gunshot / spoken interlude)
    comp_env = env_follow(x, 8.0, 130.0)
    over = 20 * np.log10(comp_env + 1e-9) + 15.0
    KNEE = 6.0; RATIO = 2.1
    gr_db = np.where(over <= -KNEE / 2, 0.0,
            np.where(over >= KNEE / 2, -over * (1 - 1 / RATIO),
                     -(1 - 1 / RATIO) * (over + KNEE / 2) ** 2 / (2 * KNEE))) * vm
    x *= 10 ** (gr_db / 20.0)
    print("tone: hi-env p50/p95 dB", [round(float(20 * np.log10(np.percentile(env_hi[sel], q) + 1e-9)), 1) for q in (50, 95)],
          "de-ess mean/max dB", round(float(np.mean(red_db[sel])), 2), round(float(np.max(red_db)), 2),
          "comp mean/min dB", round(float(np.mean(gr_db[sel])), 2), round(float(gr_db.min()), 2))
    # level the processed sung lines to the raw sung-line RMS, soft-limit their peaks, and splice them back: the gunshot,
    # tinnitus ring and spoken interlude outside the sung windows stay exactly as they were
    msum = float(voice_m.sum())
    rms_old = float(np.sqrt(np.sum((orig ** 2) * voice_m) / msum)); rms_new = float(np.sqrt(np.sum((x ** 2) * voice_m) / msum))
    x *= rms_old / rms_new
    a = np.abs(x); pk = 0.95; knee = 0.88
    overp = a > knee; lim_n = int(overp.sum())
    x[overp] = np.sign(x[overp]) * (knee + (pk - knee) * np.tanh((a[overp] - knee) / (pk - knee)))
    final = orig.copy(); xf = int(0.015 * SR)
    for line, (la, lb) in lines.items():
        a0 = max(0, int((la - 0.02) * SR)); b0 = min(N, int((lb + 0.022) * SR)); wn = b0 - a0
        w = np.ones(wn); fi = min(xf, wn // 2); w[:fi] = np.linspace(0, 1, fi); w[-fi:] = np.linspace(1, 0, fi)
        final[a0:b0] = orig[a0:b0] * (1 - w) + x[a0:b0] * w
    out_mask = 1.0 - voice_m
    print("master: sung-line rms raw/new", round(rms_old, 4), round(float(np.sqrt(np.sum((final ** 2) * voice_m) / msum)), 4),
          "peak", round(float(np.abs(final).max()), 3), "limited samples", lim_n,
          "outside-event rms raw/new", round(float(np.sqrt(np.sum((orig ** 2) * out_mask) / max(1.0, out_mask.sum()))), 4),
          round(float(np.sqrt(np.sum((final ** 2) * out_mask) / max(1.0, out_mask.sum()))), 4),
          "bands old", bands(orig), "new", bands(final))
    sf.write(OUT, final.astype(np.float32), SR, subtype="PCM_16")
    print("wrote", OUT, os.path.getsize(OUT), "bytes in", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()

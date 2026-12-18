"""QA for revision 2 songs: decoded peaks, RMS (whole / Act 1 parts / sections), bands, optional vocal-vs-bed check.
Usage: python qa2.py"""
import os, sys, numpy as np, librosa

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PIL = os.path.join(ROOT, "godot", "hula", "audio", "pillar")
BPM = 134.4; BEAT = 60 / BPM; BAR = 4 * BEAT; T0 = 22.0


def db(x):
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12))


def bands(y, sr):
    S = np.abs(librosa.stft(y, n_fft=4096, hop_length=1024)) ** 2
    f = librosa.fft_frequencies(sr=sr, n_fft=4096)
    out = []
    for lo, hi in [(20, 55), (55, 120), (120, 300), (300, 2000), (2000, 5000), (5000, 12000), (12000, 20000)]:
        out.append(float(10 * np.log10(S[(f >= lo) & (f < hi)].sum(0).mean() + 1e-12)))
    return out


def main():
    y, sr = librosa.load(os.path.join(PIL, "pillar_intro.ogg"), sr=None, mono=False)
    m = y.mean(0)
    print("intro: %.6f s  stereo peak %.3f  ch-RMS %.2f dB  mono-RMS %.2f dB" % (y.shape[1] / sr, np.abs(y).max(), db(y), db(m)))
    parts = [("0-1.5 wind", 0, 1.5), ("1.5-8.7 rumble", 1.5, 8.7), ("8.7-9.2 thud", 8.7, 9.2), ("9.2-10 lights", 9.2, 10.0),
             ("10-14.6 pad/choir", 10.0, 14.6), ("14.6-20.4 sing", 14.6, 20.4), ("20.4-22 swell", 20.4, 22.0),
             ("22-36.3 S1", 22.0, 36.2857), ("36.3-50.6 S2", 36.2857, 50.5714), ("50.6-64.9 S3", 50.5714, 64.8571),
             ("64.9-79.1 S4", 64.8571, 79.1429), ("79.1-93.4 S5", 79.1429, 93.4286), ("93.4-107.7 S6", 93.4286, 107.7143),
             ("107.7-122 S7", 107.7143, 122.0), ("122-136.3 S8", 122.0, 136.2857), ("136.3-150.6 S9", 136.2857, 150.5714)]
    for nm, a, b in parts:
        seg = m[int(a * sr):int(b * sr)]
        print("  %-18s rms %6.2f dB  peak %.3f" % (nm, db(seg), float(np.abs(seg).max())))
    print("  bands dB (20-55,55-120,120-300,300-2k,2-5k,5-12k,12-20k):", " ".join("%.1f" % v for v in bands(m, sr)))
    print("  song bands:", " ".join("%.1f" % v for v in bands(m[int(22 * sr):int(150 * sr)], sr)))
    y, sr = librosa.load(os.path.join(PIL, "pillar_fight_loop.ogg"), sr=None, mono=False)
    m = y.mean(0)
    print("loop: %.6f s (%d samples) stereo peak %.3f ch-RMS %.2f dB mono-RMS %.2f dB" % (y.shape[1] / sr, y.shape[1], np.abs(y).max(), db(y), db(m)))
    print("  bands:", " ".join("%.1f" % v for v in bands(m, sr)))
    print("  seam step %.4f (p99.9 step %.4f)" % (np.abs(m[0] - m[-1]), np.percentile(np.abs(np.diff(m)), 99.9)))


if __name__ == "__main__":
    main()

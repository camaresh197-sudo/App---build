"""Master the title song for clarity after build_title_song.py has summed it.

Usage: python3 master_title_song.py [song.ogg]   (default: godot/hula/audio/title/piece_of_shit.ogg, rewritten in place)

build_title_song.py leaves the mix loud and low-mid heavy (the 1-4 kHz band where the words live sits 5-7 dB under 500-1 kHz).
This is the mastering pass that fixes that on the encoded song: a little less mud and honk, more presence and air, a gentle sub cleanup,
then a headroom trim so the game's Master limiter (ceiling -1 dB) has nothing to shave off. The EQ is minimum-phase biquads
(the same kind a mixing desk uses), so there is no pre-ringing on the kick or the snare.
"""
import os, subprocess, sys, tempfile
import numpy as np
from scipy.signal import butter, sosfilt, tf2sos

SR = 44100
ROOT = os.path.abspath(os.path.dirname(os.path.abspath(__file__)) + "/../../godot/hula")
SONG = ROOT + "/audio/title/piece_of_shit.ogg"
PEAK_DB = -1.2          # sample peak of the OGG master; Vorbis adds ~0.3 dB of overshoot, leaving true peak under -1 dB


def _peak(fc, Q, g):
    A = 10 ** (g / 40.0); w0 = 2 * np.pi * fc / SR; al = np.sin(w0) / (2 * Q)
    b = [1 + al * A, -2 * np.cos(w0), 1 - al * A]; a = [1 + al / A, -2 * np.cos(w0), 1 - al / A]
    return tf2sos(np.array(b) / a[0], np.array(a) / a[0])


def _shelf(fc, g, high=True, S=0.7):
    A = 10 ** (g / 40.0); w0 = 2 * np.pi * fc / SR; cw = np.cos(w0); sw = np.sin(w0)
    al = sw / 2 * np.sqrt((A + 1 / A) * (1 / S - 1) + 2); k = 2 * np.sqrt(A) * al
    if high:
        b = [A * ((A + 1) + (A - 1) * cw + k), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - k)]
        a = [(A + 1) - (A - 1) * cw + k, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - k]
    else:
        b = [A * ((A + 1) - (A - 1) * cw + k), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - k)]
        a = [(A + 1) + (A - 1) * cw + k, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - k]
    return tf2sos(np.array(b) / a[0], np.array(a) / a[0])


def chain():
    # 1) sub rumble out. 2) cut the boxy 240 Hz mud, the 430 Hz cardboard and a little 800 Hz honk. 3) bring the voice forward
    # at 1.3 kHz and 2.8 kHz. 4) air shelf at 6.5 kHz. 5) tiny low shelf trim so the kick/bass still hold the bottom without covering the words.
    return [tf2sos(*butter(2, 28, "high", fs=SR, output="ba")), _peak(240, 0.9, -2.5), _peak(430, 1.0, -1.5), _peak(800, 1.2, -1.0),
            _peak(1300, 0.8, 1.5), _peak(2800, 0.75, 3.2), _shelf(6500, 3.2, True), _shelf(110, -0.5, False)]


BANDS = [(20, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 16000)]


def report(x, tag):
    m = x.mean(1); pk = 20 * np.log10(np.abs(x).max() + 1e-12); rms = 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-12)
    n = 4096; hop = 2048; win = np.hanning(n); acc = np.zeros(n // 2 + 1); cnt = 0
    for i in range(0, len(m) - n, hop):
        acc += np.abs(np.fft.rfft(m[i:i + n] * win)) ** 2; cnt += 1
    f = np.fft.rfftfreq(n, 1 / SR); out = [10 * np.log10(acc[(f >= lo) & (f < hi)].sum() / cnt / (n * n / 4) + 1e-12) for lo, hi in BANDS]
    print(f"{tag}: peak {pk:5.2f} dBFS  rms {rms:6.2f} dBFS  crest {pk - rms:4.1f} dB  L/R corr {np.corrcoef(x[:, 0], x[:, 1])[0, 1]:.3f}")
    print("  bands 20-60, 60-120, 120-250, 250-500, 500-1k, 1-2k, 2-4k, 4-8k, 8-16k:", " ".join(f"{v:6.1f}" for v in out))


def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(SR), "-"], check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)


def master(path=SONG, peak_db=PEAK_DB, verbose=True):
    x = decode(path)
    if verbose: report(x, "before")
    y = x.copy()
    for s in chain():
        y = sosfilt(s, y, axis=0)
    y *= 10 ** (peak_db / 20.0) / np.abs(y).max()
    d = os.path.dirname(os.path.abspath(path)); fd, tmp = tempfile.mkstemp(suffix=".ogg", dir=d); os.close(fd)
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "pipe:0", "-c:a", "libvorbis", "-q:a", "5", tmp], input=y.astype(np.float32).tobytes(), check=True)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    if verbose: report(decode(path), "after ")
    return path


if __name__ == "__main__":
    master(sys.argv[1] if len(sys.argv) > 1 else SONG)

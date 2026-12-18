"""QA: band balance, section levels, and Whisper transcripts for the pillar audio.
Usage: python qa.py [songs|vox|all]"""
import glob, os, sys, json
import numpy as np, librosa, soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PIL = os.path.join(ROOT, "godot", "hula", "audio", "pillar")
WF = os.path.join(ROOT, "tools", ".cache", "whisper", "models--Systran--faster-whisper-base.en", "snapshots", "3d3d5dee26484f91867d81cb899cfcf72b96be6c")
ASR = None


def asr(path_or_y, sr=None):
    global ASR
    from faster_whisper import WhisperModel
    if ASR is None:
        ASR = WhisperModel(WF, device="cpu", compute_type="int8", local_files_only=True)
    if isinstance(path_or_y, str):
        path_or_y, _ = librosa.load(path_or_y, sr=16000, mono=True)
    segs, info = ASR.transcribe(path_or_y.astype(np.float32), language="en", beam_size=3, vad_filter=False)
    return [(round(s.start, 2), round(s.end, 2), s.text.strip()) for s in segs]


def bands(y, sr):
    S = np.abs(librosa.stft(y, n_fft=4096, hop_length=1024)) ** 2
    f = librosa.fft_frequencies(sr=sr, n_fft=4096)
    out = {}
    for name, lo, hi in [("sub<55", 20, 55), ("bass55-120", 55, 120), ("lowmid120-300", 120, 300), ("mid300-2k", 300, 2000),
                         ("pres2-5k", 2000, 5000), ("air5-12k", 5000, 12000), (">12k", 12000, 20000)]:
        out[name] = float(10 * np.log10(S[(f >= lo) & (f < hi)].sum(0).mean() + 1e-12))
    return out


def songs():
    for nm in ("pillar_intro.ogg", "pillar_fight_loop.ogg"):
        p = os.path.join(PIL, nm)
        y, sr = librosa.load(p, sr=None, mono=True)
        print("==", nm, "sr", sr, "dur %.4f" % (len(y) / sr), "peak %.3f" % np.abs(y).max())
        b = bands(y, sr)
        print("   bands dB:", " ".join("%s %.1f" % (k, v) for k, v in b.items()))
        if nm.startswith("pillar_intro"):
            for i in range(8):
                a = 4.0 + i * 4 * 60 / 168.0; e = a + 4 * 60 / 168.0
                seg = y[int(a * sr):int(e * sr)]
                print("   S%d %.3f-%.3f rms %.2f dB peak %.3f" % (i + 1, a, e, 20 * np.log10(np.sqrt(np.mean(seg ** 2))), np.abs(seg).max()))
            seg = y[:int(4.0 * sr)]
            print("   intro 0-4 rms %.2f dB peak %.3f" % (20 * np.log10(np.sqrt(np.mean(seg ** 2))), np.abs(seg).max()))
            seg = y[int(49.714 * sr):]
            print("   tail 49.714-50 rms %.2f dB peak %.3f" % (20 * np.log10(np.sqrt(np.mean(seg ** 2))), np.abs(seg).max()))
        else:
            for i in range(4):
                a = i * 4 * 60 / 168.0; e = a + 4 * 60 / 168.0
                seg = y[int(a * sr):int(e * sr)]
                print("   block %d rms %.2f dB" % (i, 20 * np.log10(np.sqrt(np.mean(seg ** 2)))))


def vox():
    only = sys.argv[2:] if len(sys.argv) > 2 else None
    for p in sorted(glob.glob(os.path.join(PIL, "vox_*.ogg"))):
        nm = os.path.basename(p)
        if only and not any(o in nm for o in only):
            continue
        r = asr(p)
        print("%-32s %s" % (nm, " | ".join(x[2] for x in r)))


def intro_asr():
    p = os.path.join(PIL, "pillar_intro.ogg")
    y, sr = librosa.load(p, sr=16000, mono=True)
    for a, b, t in asr(y):
        if a >= 3.5:
            print("  %6.2f-%6.2f %s" % (a, b, t))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("songs", "all"):
        songs()
    if cmd in ("vox", "all"):
        vox()
    if cmd == "intro":
        intro_asr()

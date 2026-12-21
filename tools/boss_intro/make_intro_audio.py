#!/usr/bin/env python3
"""Boss intro voice lines: the announcer and Jeff's count-in.

Announcer (2026-12-21, user: "Use the same announcer we had for the trump level"): the anthem level's XTTS-v2
announcer ("Damien Black", speed 0.82, phrases written by tools/boss_intro/gen_announcer_xtts.py), run through the
same PA chain as tools/trump_anthem/prep_anthem_audio.py (trim, level, slap echo, band filter, presence, soft knee,
fade). The old Piper en_US-ryan-high line was replaced. Jeff: SoulX-Singer in his voice (prompt = tools/scratch/soulx's C4 prompt, targets
built by this repo's soulx_meta2 style: one note per word), rendered offline. The raw SoulX render is kept as
tools/boss_intro/jeff_intro_raw.ogg (4.35 s). It goes to godot/hula/audio/boss_intro/{announcer,jeff_intro}.ogg.

2026-12-20 (user: a pause before "one two three"; "one two three spoken slightly slower"; "Don't change the pitch of
his voice. Just the speed about 30%"): Jeff's line is re-cut from the raw render: "It's your gay idol Jeff! Get ready
for my gayness!" (0..SPLIT) is untouched, then a PAUSE of silence, then "One, two, three!" (SPLIT..end) is
time-stretched by Rubber Band at tempo SLOW = 0.72 (28% slower) with pitch 1.0 and formants preserved. The count-in
still ends 0.1 s before the song: boss.gd starts the clip at -frames/30 - 0.1 and the song's t=0 is unchanged.

Jeff's mouth track is clip "INTRO" in data_jeff_lipsync.json: phone-level visemes per word (same 7 shape keys as
tools/boss_jeff/lipsync.py), full-strength vowels opened by the loudness envelope and smoothed both ways, so the
count-in reads as words and not just an envelope (the first ten words' spans are the raw render's energy dips, the
count-in's are its landmarks scaled by the stretch and the pause). Frames are 30 fps from the start of the clip file.

Run (full rebuild, needs a fresh SoulX render; announcer comes from the XTTS phrase wavs):
  python3 tools/boss_intro/make_intro_audio.py --jeff-wav GENERATED.wav
Regenerate the announcer only from the XTTS phrase wavs (tools/boss_intro/gen_announcer_xtts.py, no SoulX):
  python3 tools/boss_intro/make_intro_audio.py --announcer
Re-cut Jeff's line from the kept raw ogg (no Piper, no SoulX):
  python3 tools/boss_intro/make_intro_audio.py --retime
"""
import argparse, json, math, os, subprocess, tempfile, wave
import numpy as np
import soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SR24 = 24000
HERE = os.path.dirname(os.path.abspath(__file__))
HULA = os.path.join(ROOT, "godot", "hula")
LIPS = os.path.join(HULA, "data", "data_jeff_lipsync.json")
RAW_OGG = os.path.join(HERE, "jeff_intro_raw.ogg")
announcer_wavs = os.path.join(os.environ.get("TEMP", tempfile.gettempdir()), "opencode", "boss_intro_voice")
LINES = {
    "announcer": (None, "Ladies and gentlemen! It's time to give it up for Jeff and Patrick!", 1.0),
    "jeff_intro": (None, "It's your gay idol Jeff! Get ready for my gayness! One, two, three!", 1.0),
}
# the raw SoulX line's landmarks (seconds): "gayness!" ends and the count-in begins at SPLIT; the count-in words start
# at ONE/TWO/THREE (the /s/ of gayness ends 2.58, /w/ of One at 2.60, /t/ burst of two at 3.08, /th/ of three at 3.50)
SPLIT = 2.585
RAW_END = 4.352
ONE, TWO, THREE = 2.60, 3.08, 3.50
PAUSE = 0.45          # quiet beat between "gayness!" and "One, two, three!"
SLOW = 0.72           # tempo factor for the count-in (28% slower, same pitch)
COUNT_WORDS = ("One", "two", "three")
FPS = 30
# ---- Jeff's mouth track (2026-12-20, user: "make him mouth the words more... he's not talking with his mouth, it's
# not synced up with his lips"): phone-level visemes (AI, E, O, U, MBP, FV, LN; the keys tools/boss_jeff/lipsync.py
# writes), full-strength so every word reads. The old track held one vowel per word scaled by the envelope, so the
# count-in peaked at 0.35-0.49 and "two" was just a closed pucker.
VOWEL_VIS = {
    "AA": (0.95, 0.08, 0.00, 0.00, 0, 0, 0),      # ʌ / æ / a (One)
    "AI": (0.95, 0.18, 0.00, 0.00, 0, 0, 0),      # aɪ (idol, my)
    "EH": (0.55, 0.80, 0.00, 0.00, 0, 0, 0),      # ɛ / e (Jeff, Get, ready, gay)
    "EE": (0.28, 0.92, 0.00, 0.00, 0, 0, 0),      # i / ɪ (It's, three)
    "OH": (0.55, 0.06, 0.80, 0.12, 0, 0, 0),      # ɔ / oʊ (your, for)
    "OO": (0.45, 0.00, 0.40, 0.80, 0, 0, 0),      # u (two): opened up so it reads as a word, not a shut pucker
    "ER": (0.40, 0.35, 0.12, 0.12, 0, 0, 0),      # ə / ɜ / r
}
CONS_VIS = {
    "W": (0.15, 0.00, 0.10, 0.88, 0, 0, 0), "Y": (0.30, 0.60, 0.00, 0.00, 0, 0, 0),
    "MBP": (0, 0, 0, 0, 1.0, 0, 0), "FV": (0.05, 0, 0, 0, 0, 0.95, 0),
    "LN": (0.15, 0.12, 0, 0, 0, 0, 0.85), "SIB": (0.15, 0.28, 0, 0, 0, 0, 0),
}
WORD_PHONES = {
    "it's": ["EE", "LN", "SIB"], "your": ["Y", "OH", "ER"], "gay": ["SIB", "EH", "EE"],
    "idol": ["AI", "LN", "ER", "LN"], "jeff": ["SIB", "EH", "FV"], "get": ["SIB", "EH", "LN"],
    "ready": ["ER", "EH", "LN", "EE"], "for": ["FV", "OH"], "my": ["MBP", "AI"],
    "gayness": ["SIB", "EH", "EE", "LN", "ER", "SIB"],
    "one": ["W", "AA", "LN"], "two": ["LN", "OO"], "three": ["LN", "ER", "EE"],
}
CONS_LEN = 0.06                               # seconds per consonant phone
# the prefix's word boundaries in the raw render (seconds): energy dips after It's, your, idol, the gap before Jeff,
# then Get, ready, for, my, gayness (read off the 30 fps envelope; proportional letter cuts gave zero-length "my" and
# a 0.03 s "Get")
PREFIX_CUTS = (0.0, 0.10, 0.30, 0.57, 1.00, 1.30, 1.50, 1.73, 1.90, 2.07, SPLIT)
FACE_TAIL = [0.6, 0.0, 0.25, 0.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]   # smile 0.6, brows 0.25 (as before)


def read_wav(path):
    w = wave.open(path, "rb")
    sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
    x = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768.0
    w.close()
    if ch > 1: x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def write_wav(path, x, sr):
    w = wave.open(path, "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes())
    w.close()


def decode(src, dst):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", dst], check=True)


def trim_level(wav_in, wav_out):
    """raw SoulX render: trim the silence, level it like the vox clips (kept at 44.1 kHz mono PCM)"""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav_in,
                    "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                    "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", wav_out], check=True)


def retime(raw_wav, final_wav):
    """cut the raw line at SPLIT, stretch the count-in by Rubber Band (tempo SLOW, pitch 1, formant preserved) and
    join with a PAUSE of silence; writes the finished pre-encode wav"""
    x, sr = read_wav(raw_wav)
    a = int(round(SPLIT * sr))
    pre, post = x[:a], x[a:]
    tdir = tempfile.mkdtemp(prefix="boss_intro_")
    try:
        cin = os.path.join(tdir, "count.wav"); cout = os.path.join(tdir, "count_slow.wav")
        write_wav(cin, post, sr)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", cin,
                        "-af", "rubberband=tempo=%.4f:pitch=1.0:formant=preserved" % SLOW,
                        "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", cout], check=True)
        slow, _ = read_wav(cout)
        y = np.concatenate([pre, np.zeros(int(round(PAUSE * sr)), np.float32), slow])
        f = min(132, len(y) // 4)
        y[:f] *= np.linspace(0.0, 1.0, f, dtype=np.float32)
        y[-f:] *= np.linspace(1.0, 0.0, f, dtype=np.float32)
        write_wav(final_wav, y, sr)
        print("retime: prefix %.3f s + pause %.2f s + count-in %.3f -> %.3f s (stretch x%.3f)"
              % (SPLIT, PAUSE, len(post) / sr, len(y) / sr, len(slow) / float(len(post))))
    finally:
        for fn in ("count.wav", "count_slow.wav"):
            p = os.path.join(tdir, fn)
            if os.path.exists(p): os.remove(p)
        os.rmdir(tdir)
    return y, sr


def encode(final_wav, out_ogg):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", final_wav, "-af", "loudnorm=I=-16:TP=-1.5",
                    "-ar", "44100", "-ac", "1", "-c:a", "libvorbis", "-q:a", "5", out_ogg], check=True)


def _pa_trim(y, thr_db=-42.0, pad=0.03):
    e = np.abs(y); pk = e.max() + 1e-9; thr = pk * 10 ** (thr_db / 20.0)
    nz = np.nonzero(e > thr)[0]
    if len(nz) == 0: return y
    a = max(0, nz[0] - int(pad * SR24)); b = min(len(y), nz[-1] + int(0.10 * SR24))
    out = y[a:b].copy()
    f = int(0.008 * SR24); out[:f] *= np.linspace(0, 1, f); out[-f:] *= np.linspace(1, 0, f)
    return out


def install_announcer():
    """XTTS 'Damien Black' phrase wavs (gen_announcer_xtts.py) -> the anthem's PA chain -> audio/boss_intro/announcer.ogg
    (chain copied from tools/trump_anthem/prep_anthem_audio.py so both levels' announcers match)"""
    import scipy.signal as ss
    root = announcer_wavs
    global HULA
    # phrase wavs are 24 kHz mono float
    def load(nm):
        y, sr = sf.read(os.path.join(root, nm))
        if y.ndim > 1: y = y.mean(axis=1)
        y = y.astype(np.float64)
        if sr != SR24: y = ss.resample_poly(y, SR24, sr)
        return y
    def rms(y): return float(np.sqrt(np.mean(y ** 2) + 1e-12))
    phr = [_pa_trim(load("a1.wav")), _pa_trim(load("a2.wav"))]
    gaps = [0.50]
    parts = [phr[0]]
    for i, g in enumerate(gaps):
        parts.append(np.zeros(int(g * SR24))); parts.append(phr[i + 1])
    ann = np.concatenate(parts)
    ann *= 0.16 / max(rms(ann), 1e-6)
    echo = np.zeros(len(ann) + int(0.9 * SR24))
    echo[:len(ann)] += ann
    for dly, g, lo, hi in ((0.14, 0.30, 300, 3500), (0.31, 0.16, 250, 2800), (0.52, 0.08, 200, 2200)):
        d = int(dly * SR24)
        tap = ss.sosfilt(ss.butter(2, [lo, hi], btype="band", fs=SR24, output="sos"), ann)
        echo[d:d + len(ann)] += tap * g
    echo = ss.sosfilt(ss.butter(2, [110, 7500], btype="band", fs=SR24, output="sos"), echo)
    hp = ss.sosfilt(ss.butter(2, 2400, btype="high", fs=SR24, output="sos"), echo)
    echo = echo + 0.25 * hp
    echo = np.tanh(echo * 1.6) / np.tanh(1.6)
    echo = echo / (np.abs(echo).max() + 1e-9) * 0.94
    f = int(0.5 * SR24); echo[-f:] *= np.linspace(1, 0, f) ** 1.3
    tdir = tempfile.mkdtemp(prefix="boss_ann_")
    try:
        wav = os.path.join(tdir, "announce.wav")
        sf.write(wav, echo.astype(np.float32), SR24, subtype="PCM_16")
        out_ogg = os.path.join(HULA, "audio", "boss_intro", "announcer.ogg")
        os.makedirs(os.path.dirname(out_ogg), exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ar", "44100", "-ac", "1",
                        "-c:a", "libvorbis", "-q:a", "5", out_ogg], check=True)
        print("announcer ->", out_ogg, "%.2f s (phrases %s)" % (len(echo) / SR24, [round(len(p) / SR24, 2) for p in phr]))
    finally:
        for fn in os.listdir(tdir): os.remove(os.path.join(tdir, fn))
        os.rmdir(tdir)


def mouth(wav, text):
    """30 fps mouth track + word spans. Every word span is split into phones (WORD_PHONES) and each phone's viseme
    fills the frames it covers (consonants short and crisp, vowels hold the note); vowels open with the loudness
    envelope (0.86..1.0), silence is a resting mouth, then the track is smoothed both ways for coarticulation"""
    x, sr = read_wav(wav)
    hop = sr // FPS
    n = int(math.ceil(len(x) / float(hop)))
    env = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) for i in range(n)])
    env = env / max(float(env.max()), 1e-6)
    env = np.convolve(env, [0.25, 0.5, 0.25], "same")
    words = text.replace("!", "").replace(",", "").split()
    pre_n = len(words) - len(COUNT_WORDS)
    spans = [(PREFIX_CUTS[k], PREFIX_CUTS[k + 1]) for k in range(pre_n)]
    # count-in spans: raw landmarks -> stretched time after SPLIT + PAUSE
    def cv(t): return SPLIT + PAUSE + (t - SPLIT) / SLOW
    spans += [(cv(ONE), cv(TWO)), (cv(TWO), cv(THREE)), (cv(THREE), cv(RAW_END))]
    tgt = np.zeros((n, 7)); vow = np.zeros(n, bool)
    for k, (s0, s1) in enumerate(spans):
        ph = WORD_PHONES.get(words[k].lower().replace("\u2019", "'"))
        if not ph:                                   # unknown word: old first-vowel guess
            v = [ch for ch in words[k].lower() if ch in "aeiou"]
            ph = [{"a": "AA", "e": "EH", "i": "EE", "o": "OH", "u": "OO"}.get(v[0] if v else "a", "AA")]
        nv = sum(1 for p in ph if p in VOWEL_VIS); nc = len(ph) - nv
        span = max(0.05, s1 - s0)
        cl = min(CONS_LEN, span * 0.42 / nc) if nc else 0.0
        vl = max(0.02, (span - cl * nc) / max(1, nv))
        tt = s0
        for p in ph:
            L = vl if p in VOWEL_VIS else cl
            f0 = int(math.ceil(tt * FPS - 1e-6)); f1 = min(n, int(math.ceil((tt + L) * FPS - 1e-6)))
            tgt[f0:f1] = VOWEL_VIS.get(p) or CONS_VIS[p]
            if p in VOWEL_VIS: vow[f0:f1] = True
            tt += L
    amp = 0.86 + 0.14 * np.clip(env / 0.55, 0.0, 1.0)
    tgt[vow] *= amp[vow, None]
    tgt[env < 0.045] = 0.0                           # silence: resting mouth
    a = 1.0 - math.exp(-1.0 / (FPS * 0.035))         # coarticulation, as in tools/boss_jeff/lipsync.py
    fwd = tgt.copy(); bwd = tgt.copy()
    for f in range(1, n): fwd[f] = fwd[f - 1] + a * (tgt[f] - fwd[f - 1])
    for f in range(n - 2, -1, -1): bwd[f] = bwd[f + 1] + a * (tgt[f] - bwd[f + 1])
    out = np.clip(np.maximum(fwd, bwd) * 0.5 + (fwd + bwd) * 0.25, 0.0, 1.0)
    frames = [[round(float(v), 2) for v in out[i]] + FACE_TAIL for i in range(n)]
    ws = [[words[k], round(spans[k][0], 3), round(spans[k][1], 3)] for k in range(len(words))]
    return frames, ws


def install_intro_wav(raw_wav, text):
    """raw (trimmed) wav -> retimed ogg + INTRO lipsync entry; prints the summary"""
    global HULA
    out_ogg = os.path.join(HULA, "audio", "boss_intro", "jeff_intro.ogg")
    os.makedirs(os.path.dirname(out_ogg), exist_ok=True)
    tdir = tempfile.mkdtemp(prefix="boss_intro_")
    try:
        final_wav = os.path.join(tdir, "final.wav")
        retime(raw_wav, final_wav)
        encode(final_wav, out_ogg)
        chk = os.path.join(tdir, "check.wav"); decode(out_ogg, chk)
        fr, ws = mouth(chk, text)
        d = json.load(open(LIPS))
        d["clips"]["INTRO"] = {"text": text, "timing": "phones+stretch", "words": ws, "frames": fr}
        json.dump(d, open(LIPS, "w"), separators=(",", ":"))
        print("INTRO lipsync:", len(fr), "frames", round(len(fr) / 30.0, 3), "s; count-in:",
              " ".join("%s@%.2f-%.2f" % (w, a, b) for w, a, b in ws[-3:]))
    finally:
        for fn in os.listdir(tdir): os.remove(os.path.join(tdir, fn))
        os.rmdir(tdir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models"); ap.add_argument("--jeff-wav"); ap.add_argument("--retime", action="store_true")
    ap.add_argument("--announcer", action="store_true", help="rebuild announcer.ogg from the XTTS phrase wavs only")
    a = ap.parse_args()
    if a.announcer:
        install_announcer()
        return
    if a.retime:
        tdir = tempfile.mkdtemp(prefix="boss_intro_")
        try:
            raw = os.path.join(tdir, "raw.wav"); decode(RAW_OGG, raw)
            install_intro_wav(raw, LINES["jeff_intro"][1])
        finally:
            for fn in os.listdir(tdir): os.remove(os.path.join(tdir, fn))
            os.rmdir(tdir)
        return
    if not a.jeff_wav:
        ap.error("--jeff-wav is required unless --retime or --announcer is given")
    install_announcer()
    tdir = tempfile.mkdtemp(prefix="boss_intro_")
    try:
        raw = os.path.join(tdir, "raw.wav"); trim_level(a.jeff_wav, raw)
        install_intro_wav(raw, LINES["jeff_intro"][1])
    finally:
        for fn in os.listdir(tdir): os.remove(os.path.join(tdir, fn))
        os.rmdir(tdir)


if __name__ == "__main__":
    main()

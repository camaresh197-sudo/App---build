"""Piper-TTS voices for the Pillar of Jeff level.

  Jeff spoken taunts (en_US-bryce-medium, light clean-up)  -> godot/hula/audio/pillar/vox_jeff_taunt_N.ogg   (legacy v1, not installed)
  SUIT robot-suit voice (en_US-ryan-high + robot chain)    -> godot/hula/audio/pillar/vox_suit_*.ogg         (legacy v1, installed clips kept)
  SUIT intro-song hero lines + REDLINE ROCKET shouts (WAV, mixed by build_songs.py) -> WORK/suit_song/*.wav
  WORK/vox_manifest.json: durations and placement hints

Usage: python build_vox_piper.py [WORK_DIR]                 # full (legacy oggs + WAVs)
       python build_vox_piper.py --suit-song [WORK_DIR]    # ONLY re-render WORK/suit_song/*.wav (no installed ogg touched)
       python build_vox_piper.py --clips=duet_4,punch [WORK_DIR]  # ONLY those SUIT_CLIPS -> WORK/suit_clips/*.ogg (QA first, copy by hand)
"""
import json, os, re, subprocess, sys, tempfile
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, iirpeak, lfilter
import librosa

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MODELS = os.path.join(ROOT, "tools", "models")
OUT = os.path.join(ROOT, "godot", "hula", "audio", "pillar")
SUIT_SONG_ONLY = "--suit-song" in sys.argv
CLIPS_ONLY = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--clips=")), None)
_pos = [a for a in sys.argv[1:] if not a.startswith("--")]
WORK = os.path.abspath(_pos[0]) if _pos else os.path.join(os.environ.get("TEMP", "."), "opencode", "pillar_work")
SR = 44100
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(WORK, "suit_song"), exist_ok=True)

from piper.voice import PiperVoice
from piper import SynthesisConfig

_voices = {}


def voice(name):
    if name not in _voices:
        _voices[name] = PiperVoice.load(os.path.join(MODELS, name + ".onnx"), config_path=os.path.join(MODELS, name + ".onnx.json"), use_cuda=False)
    return _voices[name]


def tts(name, text, length_scale=1.0, noise_scale=0.667, noise_w=0.8):
    cfg = SynthesisConfig(length_scale=length_scale, noise_scale=noise_scale, noise_w_scale=noise_w)
    chunks = list(voice(name).synthesize(text, syn_config=cfg))
    if not chunks:
        raise RuntimeError("piper: no audio for " + text)
    sr = chunks[0].sample_rate
    rate = getattr(chunks[0], "sample_rate", sr)
    x = np.concatenate([c.audio_float_array for c in chunks]).astype(np.float64)
    return x, rate


def trim(y, sr, thr=0.045, pre=0.008, fade_in=0.004, fade_out=0.02):
    """Trim leading/trailing silence (frame RMS gate with short hold)."""
    hop = max(1, int(sr * 0.005))
    nfr = (len(y) + hop - 1) // hop
    e = np.array([np.sqrt(np.mean(y[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(nfr)])
    idx = np.nonzero(e > e.max() * thr)[0]
    a = max(0, idx[0] * hop - int(pre * sr))
    b = min(len(y), (idx[-1] + 1) * hop)
    out = y[a:b].copy()
    fi = min(len(out), int(fade_in * sr)); fo = min(len(out), int(fade_out * sr))
    out[:fi] *= np.linspace(0, 1, fi)
    out[-fo:] *= np.linspace(1, 0, fo)
    return out


def resample(y, sr):
    return y if sr == SR else librosa.resample(y, orig_sr=sr, target_sr=SR)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, "high", fs=SR, output="sos"), x)


def lp(x, f, order=2):
    return sosfilt(butter(order, f, "low", fs=SR, output="sos"), x)


def peaking(x, f, q=1.0, gain=1.0):
    b, a = iirpeak(f, q, fs=SR)
    r = lfilter(b, a, x)
    return x + gain * r


def compress(x, thresh=0.25, ratio=4.0, att=0.005, rel=0.08):
    """Simple feed-forward envelope compressor (mono)."""
    env = np.abs(x)
    a_c = np.exp(-1.0 / (att * SR)); r_c = np.exp(-1.0 / (rel * SR))
    # vectorised-ish smoothing in blocks of 16 samples for speed
    hop = 16
    nb = (len(env) + hop - 1) // hop
    e = np.maximum.reduceat(np.pad(env, (0, nb * hop - len(env))), np.arange(0, nb * hop, hop))
    out = np.empty(nb)
    cur = 1.0
    for i in range(nb):
        v = e[i]
        c = a_c if v > cur else r_c
        cur = c * cur + (1 - c) * v
        out[i] = cur
    env = np.interp(np.arange(len(x)), np.arange(nb) * hop + hop / 2, out)
    gain = np.where(env > thresh, (thresh + (env - thresh) / ratio) / np.maximum(env, 1e-9), 1.0)
    return x * gain


def write_ogg(x, path, q=4, max_peak=0.87):
    """Encode mono OGG Vorbis; decode and trim gain until the decoded peak is <= max_peak (Vorbis overshoot)."""
    x = np.asarray(x, dtype=np.float64).copy()
    with tempfile.TemporaryDirectory() as d:
        wv = os.path.join(d, "x.wav")
        for _ in range(5):
            sf.write(wv, x, SR, subtype="PCM_16")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wv, "-ac", "1", "-ar", str(SR),
                            "-c:a", "libvorbis", "-q:a", str(q), path], check=True)
            dec, _sr = sf.read(path, always_2d=True)
            pk = float(np.abs(dec).max())
            if pk <= max_peak + 1e-4:
                break
            x *= (max_peak * 0.99) / pk


# ---------------- Jeff spoken taunts (bryce) ----------------
JEFF_TAUNTS = [
    ("taunt_1", "You thought it'd be easy? This is just the start of the show!", 2.45),
    ("taunt_2", "I am Jeff! I am Jeff! And you know I'm so gay!", 2.35),
    ("taunt_3", "Gayness trumps all, so get out of my way!", 2.15),
    ("taunt_4", "Climb, climb, little suit, climb! Try to get up here and kiss my butt!", 2.75),
    ("taunt_5", "Eat my shit, tin can! Here comes the brown!", 2.15),
    ("taunt_6", "No fair! My hat! That's so not gay!", 2.05),
]
JEFF_TEXT = {
    "taunt_1": "You thought it'd be easy? This is just the start of the show!",
    "taunt_2": "I am Jeff! I am Jeff! And you know I'm so gay!",
    "taunt_3": "Gayness trumps all, so get out of my way!",
    "taunt_4": "Climb, climb, little suit, climb! Try to get up here and kiss my butt!",
    "taunt_5": "Eat my shit, tin can! Here comes the brown!",
    "taunt_6": "No fair! My hat! That's so not gay!",
}
SHIT_CALL_TEXT = "Uh-oh! Jeff's gonna blow! Take cover, tin can — it's a shit storm!"


def jeff_finish(y):
    """light presence + compression, same family as the game's Piper lines."""
    y = hp(y, 70)
    y = peaking(y, 2800, 1.2, 0.35)
    y = compress(y / (np.abs(y).max() + 1e-9) * 0.7, 0.35, 3.0)
    y = y / (np.abs(y).max() + 1e-9) * 0.85
    return y


def jeff_taunt(text, target=2.05):
    """bryce; speed up a little if the line runs over target seconds."""
    ls = 1.0
    for _ in range(6):
        y, sr = tts("en_US-bryce-medium", text, length_scale=ls)
        y = trim(resample(y, sr), SR)
        if len(y) / SR <= target:
            break
        ls *= 0.95 * (target / (len(y) / SR))
    y = jeff_finish(y)
    return y


def jeff_shit_call(target=2.7):
    """Unhinged/strained delivery: three bursts, each a little higher and faster than the last, with a flutter."""
    phrases = [("Uh-oh!", 0.0, 0.95, 0.70), ("Jeff's gonna blow!", 0.7, 0.92, 0.85),
               ("Take cover, tin can, it's a shit storm!", 1.3, 0.88, 0.95)]
    parts = []
    for txt, semi, ls, ns in phrases:
        y, sr = tts("en_US-bryce-medium", txt, length_scale=ls, noise_scale=ns, noise_w=0.95)
        y = trim(resample(y, sr), SR)
        y = y / (np.abs(y).max() + 1e-9) * 0.8
        if semi:
            y = librosa.effects.pitch_shift(y.astype(np.float32), sr=SR, n_steps=semi).astype(np.float64)
        t = np.arange(len(y)) / SR
        # nervous flutter (5-7 Hz, growing) + slight tremolo: reads strained
        y = y * (1.0 + 0.06 * np.sin(2 * np.pi * 6.3 * t)) * (1.0 + 0.03 * np.sin(2 * np.pi * 11.0 * t))
        parts.append(y); parts.append(np.zeros(int(0.045 * SR)))
    x = np.concatenate(parts[:-1])
    # squeeze to target if it runs long
    if len(x) / SR > target:
        rate = (len(x) / SR) / target
        x = librosa.effects.time_stretch(x.astype(np.float32), rate=rate).astype(np.float64)
    return jeff_finish(x)


# ---------------- SUIT robot voice ----------------
def robotize(y, semitones=-1.3, ring_hz=98.0, slap_ms=(41.0, 82.0), drive=1.6):
    """Chunky 80s mech vocoder: pitch down + saturation + ring-mod blend + slapback + band limiting.
    Dry voice stays dominant (0.80 vs 0.34 ring) so the lines stay intelligible; ring-mod gives the mech buzz."""
    if semitones:
        y = librosa.effects.pitch_shift(y.astype(np.float32), sr=SR, n_steps=semitones).astype(np.float64)
    y = y / (np.abs(y).max() + 1e-9)
    y = hp(y, 140, 2)
    y = np.tanh(drive * y) / np.tanh(drive)
    t = np.arange(len(y)) / SR
    car = np.sin(2 * np.pi * ring_hz * t + 0.35 * np.sin(2 * np.pi * 5.0 * t)) * 0.92 + 0.08 * np.sin(2 * np.pi * 2 * ring_hz * t)
    ring = y * car
    mix = 0.80 * y + 0.34 * ring
    out = np.concatenate([mix, np.zeros(int(0.17 * SR))])
    for k, ms in enumerate(slap_ms):
        d = int(ms / 1000.0 * SR); g = 0.22 * (0.5 ** k)
        out[d:d + len(mix)] += g * mix
    out = hp(out, 160, 2)
    out = lp(out, 6600, 2)
    out = peaking(out, 2100, 1.4, 0.58)       # vocoder presence
    out = peaking(out, 420, 1.8, 0.20)        # chest chunk
    out = np.tanh(1.15 * out / (np.abs(out).max() + 1e-9))
    return out


def suit_line(phrases, gap=0.035, length_bonus=1.0):
    """phrases: list of (tts_text, semitones, length_scale). Returns raw robotized 44.1k array (untrimmed tail)."""
    parts = []
    for txt, semi, ls in phrases:
        # synthesize a touch higher then pitch down: net = semi; robotize applies its own -2.2, so compensate
        y, sr = tts("en_US-ryan-high", txt, length_scale=ls * length_bonus, noise_scale=0.55, noise_w=0.75)
        y = trim(resample(y, sr), SR)
        y = y / (np.abs(y).max() + 1e-9) * 0.8
        y = robotize(y, semitones=semi)
        y = trim(y, SR, thr=0.03, pre=0.0)
        parts.append(y)
        parts.append(np.zeros(int(gap * SR)))
    x = np.concatenate(parts[:-1])
    return x


def finish_suit(x, min_len=None):
    """Trim tail to content + 80 ms, add 6 ms lead-in, normalize (RMS -15 dB, peak <= 0.87).
    min_len (short barks): instead of dead silence, ring out with two decaying robot slapback echoes."""
    x = trim(x, SR, thr=0.02, pre=0.0, fade_in=0.0, fade_out=0.012)
    c = x.copy()
    lead = np.zeros(int(0.006 * SR))
    tail = np.zeros(int(0.080 * SR))
    y = np.concatenate([lead, c, tail])
    if min_len and len(y) / SR < min_len:
        n = int(min_len * SR) + int(0.04 * SR)
        out = np.zeros(n)
        out[:len(y)] += y
        for k, (ms, g) in enumerate(((115.0, 0.26), (230.0, 0.12))):
            d = int(ms / 1000.0 * SR)
            echo = lp(c, 3800 - 800 * k, 1) * g
            m = min(len(echo), n - d)
            if m > 0:
                out[d:d + m] += echo[:m]
        y = out
        fade = int(0.09 * SR)
        y[-fade:] *= np.linspace(1, 0, fade) ** 1.5
    else:
        y[-int(0.03 * SR):] *= np.linspace(1, 0, int(0.03 * SR))
    fi = int(0.003 * SR); y[:fi] *= np.linspace(0, 1, fi)
    rms = np.sqrt(np.mean(y[np.abs(y) > 1e-4] ** 2))
    y = y * (10 ** (-15.0 / 20) / (rms + 1e-9))
    pk = np.abs(y).max()
    if pk > 0.87:
        y *= 0.87 / pk
    return y


SUIT_CLIPS = {
    # id: (file stem, phrases, max_seconds)
    "duet_1": ("vox_suit_duet_1", [("COMING UP!", 0.5, 0.80), ("COMING UP!", 1.5, 0.80), ("CLEAR THE WAY!", 2.5, 0.80)]),
    "duet_2": ("vox_suit_duet_2", [("J, E, F, F!", 0.5, 0.55), ("JEFF'S GAYNESS TRUMPS ALL!", 2.0, 0.61)]),
    "duet_3": ("vox_suit_duet_3", [("BEEP BOOP BOP!", 0.0, 0.80), ("I'M GAY AND PROUD!", 2.0, 0.80)]),
    "duet_4": ("vox_suit_duet_4", [("THRUSTERS ON!", 0.0, 0.80), ("FULL THRUSTERS!", 1.5, 0.78), ("COMING IN HOT!", 2.5, 0.80)]),
    "punch": ("vox_suit_bark_punch", [("THRUSTERS ON!", 2.5, 0.86)]),   # rev 7: the old REDLINE ROCKET catchphrase is gone
    "redline": ("vox_suit_bark_redline", [("RED LINE!", 0.5, 0.72)]),
    "hurt": ("vox_suit_bark_hurt", [("AAARGH!", 2.5, 0.85), ("MY SUIT!", -0.5, 0.82)]),
    "win": ("vox_suit_bark_win", [("SUIT WON!", 0.5, 0.80), ("JEFF NONE!", 2.0, 0.80)]),
}
SUIT_TEXT = {
    "duet_1": "COMING UP! COMING UP! CLEAR THE WAY!",
    "duet_2": "J-E-F-F! JEFF'S GAYNESS TRUMPS ALL!",
    "duet_3": "BEEP BOOP BOP! I'M GAY AND PROUD!",
    "duet_4": "THRUSTERS ON! FULL THRUSTERS! COMING IN HOT!",
    "punch": "THRUSTERS ON!",
    "redline": "REDLINE!",
    "hurt": "ARGH! MY SUIT!",
    "win": "SUIT ONE! JEFF NONE!",
}

# Intro song lines, revision 4 (WAV in WORK/suit_song, mixed into the intro by build_songs.py).
# ALL of these are hero / SUIT voice (hero lines s5..s8 + the s9 REDLINE ROCKET hits).
# (tts_text, semitones, length_scale). Piper hears "REDLINE" as "relay" -> spell "RED LINE" for TTS.
# Display text lives in build_songs.py HERO_LINES / intro_captions().
SUIT_SONG = {
    # s5 (bars 32, 36): hero verse — rev 5 user lyric sheet
    "s2a": [("WHERE DID I GET THIS SUIT? OH WELL, LET'S CLIMB!", 0.5, 0.86)],
    "s2b": [("UP THE TALL PILLAR, A GAY FUCKING GUY!", 0.5, 0.86)],
    # s6 (bars 40, 42, 44, 46): 4-line hero chorus 1 — rev 5 changed lines 2 ("My cock throbbing, feel it squirt!") and 3
    # rev 6 user lyric sheet (2026-12-21): s3a "here I come", s3c "watch it grow", s3b "but not for this idol", s3d "powerful guns"
    "s3a": [("SUIT UP!", 0.0, 0.78), ("SUIT UP!", 1.5, 0.78), ("HERE I COME!", 2.5, 0.84)],
    "s3c": [("MY COCK THROBBING, WATCH IT GROW!", 0.5, 0.80)],
    "s3b": [("I'M SO HARD, BUT NOT FOR THIS IDOL!", 1.0, 0.90)],
    "s3d": [("I'M SO HORNY,", 0.5, 0.86), ("THESE POWERFUL GUNS!", 2.5, 0.86)],
    # s7 (bars 48, 52): hero chorus / catchphrase
    "s4a": [("HAND ON MY DICK,", 0.5, 0.86), ("UP THE PILLAR!", 2.5, 0.86)],
    "s4b": [("POWER TO THE MAX,", 0.5, 0.84), ("UP THROUGH THE ROOF!", 3.0, 0.88)],   # rev 8: he bursts out of the hangar here
    # s8 (bars 56, 58, 60, 62): 4-line hero chorus 2
    "s6a": [("I'M THE BEST!", 1.5, 0.78), ("YES, I'M COMING FOR JEFF!", 2.5, 0.82)],
    "s6c": [("TEN FEET TALL?", 1.0, 0.86), ("I'M NOT IMPRESSED!", 2.5, 0.86)],
    "s6b": [("ONE TALL PILLAR,", 1.0, 0.86), ("ONE ANNOYING FAG!", 2.5, 0.84)],
    "s6d": [("THRUSTERS ON,", 1.0, 0.86), ("TAKE THE CROWN!", 2.5, 0.84)],
    # rev 7: the s9 finale "REDLINE ROCKET!" hits are gone; card 3 is "GO! GO! GO!" (Jeff) + "Die you idol!" in the SUIT robot voice
    "die_idol": [("DIE, YOU IDOL!", 2.5, 0.84)],
    # rev 8: he lands in the chair at the end
    "my_ass": [("OW! MY ASS!", 1.0, 0.92)],
    # rev 9: the outro (build_outro.py)
    "out_take": [("I'LL BE TAKING THIS!", 1.0, 0.90)],
    "out_over": [("SHOW'S OVER.", 0.0, 0.95)],
    "out_park": [("HUH.", 0.0, 1.10), ("SO WHERE DO I PUT THIS THING?", 1.0, 0.92)],
}


def render_suit_song(man):
    """Hero SUIT intro lines -> WORK/suit_song/<id>.wav (mono 44.1 kHz, finish_suit: RMS -15 dB, peak <= 0.87)."""
    only = next((a.split("=", 1)[1].split(",") for a in sys.argv if a.startswith("--ids=")), None)   # --ids=s4b,my_ass : just these
    for sid, phrases in SUIT_SONG.items():
        if only and sid not in only: continue
        y = finish_suit(suit_line(phrases, gap=0.30 if sid == "out_park" else 0.035))      # "Huh..." (thinks) "so where"
        sf.write(os.path.join(WORK, "suit_song", sid + ".wav"), y.astype(np.float32), SR)
        man["suit_song"][sid] = {"dur": round(len(y) / SR, 3)}
        print("song", sid, round(len(y) / SR, 2), flush=True)


def render_clips(man, ids, out_dir):
    """Selected SUIT_CLIPS ids -> out_dir/<stem>.ogg (mono 44.1 kHz Vorbis q4, RMS -15 dB, decoded peak <= 0.87)."""
    os.makedirs(out_dir, exist_ok=True)
    for cid in ids:
        stem, phrases = SUIT_CLIPS[cid]
        y = finish_suit(suit_line(phrases), min_len=1.02)
        fn = stem + ".ogg"
        write_ogg(y, os.path.join(out_dir, fn), 4)
        man["suit"][cid] = {"file": fn, "text": SUIT_TEXT[cid], "dur": round(len(y) / SR, 3)}
        print("suit", cid, round(len(y) / SR, 3), flush=True)


def main():
    man = {"jeff": {}, "suit": {}, "suit_song": {}}
    if CLIPS_ONLY:
        # --clips=duet_4,punch : render ONLY these SUIT clips to WORK/suit_clips/ for QA, then copy into place by hand.
        # Never touches any other installed ogg (legacy Jeff taunts / other suit clips stay as they are).
        ids = [c for c in CLIPS_ONLY.split(",") if c]
        mp = os.path.join(WORK, "vox_manifest.json")
        if os.path.exists(mp):
            old = json.load(open(mp))
            man["jeff"] = old.get("jeff", {}); man["suit"] = old.get("suit", {}); man["suit_song"] = old.get("suit_song", {})
        render_clips(man, ids, os.path.join(WORK, "suit_clips"))
        json.dump(man, open(mp, "w"), indent=1)
        print("wrote", os.path.join(WORK, "suit_clips"), "for ids", ids, "; installed oggs untouched")
        return
    if SUIT_SONG_ONLY:
        mp = os.path.join(WORK, "vox_manifest.json")
        if os.path.exists(mp):
            old = json.load(open(mp))
            man["jeff"] = old.get("jeff", {}); man["suit"] = old.get("suit", {})
            man["suit_song"] = {k: v for k, v in old.get("suit_song", {}).items() if k.startswith("go")}
        render_suit_song(man)
        json.dump(man, open(mp, "w"), indent=1)
        print("wrote manifest (suit_song only; installed oggs untouched)")
        return
    # --- Jeff spoken taunts + the shit-attack call
    jeff_jobs = [(tid, jeff_taunt(txt, target), JEFF_TEXT[tid]) for tid, txt, target in JEFF_TAUNTS]
    jeff_jobs.append(("shit_call", jeff_shit_call(), SHIT_CALL_TEXT))
    for tid, y, text in jeff_jobs:
        y = trim(y, SR, thr=0.065, pre=0.0, fade_in=0.0, fade_out=0.02)
        y = np.concatenate([np.zeros(int(0.006 * SR)), y, np.zeros(int(0.080 * SR))])
        y[-int(0.03 * SR):] *= np.linspace(1, 0, int(0.03 * SR))
        fi = int(0.003 * SR); y[:fi] *= np.linspace(0, 1, fi)
        fn = "vox_jeff_%s.ogg" % tid
        write_ogg(y, os.path.join(OUT, fn), 4)
        man["jeff"][tid] = {"file": fn, "text": text, "dur": round(len(y) / SR, 3)}
        print("jeff", tid, round(len(y) / SR, 2), flush=True)
    # --- SUIT clips
    for cid, (stem, phrases) in SUIT_CLIPS.items():
        x = suit_line(phrases)
        y = finish_suit(x, min_len=1.02)
        fn = stem + ".ogg"
        write_ogg(y, os.path.join(OUT, fn), 4)
        man["suit"][cid] = {"file": fn, "text": SUIT_TEXT[cid], "dur": round(len(y) / SR, 3)}
        print("suit", cid, round(len(y) / SR, 2), flush=True)
    # --- SUIT song lines (WAV)
    render_suit_song(man)
    # --- GO! shout + gang layers
    go_raw = []
    for k, (semi, ls) in enumerate([(-1.0, 0.62), (0.5, 0.60), (2.0, 0.60)]):
        x = suit_line([("GO!", semi, ls)], gap=0.0)
        y = finish_suit(x)
        sf.write(os.path.join(WORK, "suit_song", "go_%d.wav" % k), y.astype(np.float32), SR)
        go_raw.append(len(y) / SR)
    man["suit_song"]["go"] = {"durs": [round(d, 3) for d in go_raw]}
    json.dump(man, open(os.path.join(WORK, "vox_manifest.json"), "w"), indent=1)
    print("wrote manifest")


if __name__ == "__main__":
    main()

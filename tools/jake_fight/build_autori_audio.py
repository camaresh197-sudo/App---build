"""AUTORI SMASH (El Charro) fighting-game audio: vaquero voice, move SFX, taunts, win/lose stings.

Voice: SoulX-Singer takes with a NEW VocalSet reference, male3 row_straight (dark baritone, ~160 Hz),
never the m9 voice used for Jeff/the chili-song vaquero nor m4/m6. Targets + prompt metadata come
from tools/jake_fight/soulx_meta_autori.py; takes are rendered by tools/pillar_audio/soulx_run.py
in the SoulX venv (default work dir E:\\hula-render\\work\\autori_soulx) and post-processed here
(EQ, light saturation, tiny room). Everything else is numpy/scipy synthesis (mariachi trumpet,
nylon guitar strums, maracas, camera flash, kiss, cannon, turd drop...) layered with cuts of the
CC0 recordings in tools/jake_fight/rec. `--piper` keeps the old Piper TTS voice as a fallback.

Outputs go to godot/hula/audio/fight/ as autori_*.ogg (voice lines: autori_v_*.ogg).
Run: python tools/jake_fight/build_autori_audio.py [--out DIR] [--raw DIR] [--voice-dir DIR]
     [--render] [--piper]
"""
import argparse
import math
import os
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
def _find_models():
    cands = [os.environ.get("HULA_MODELS", ""), os.path.join(REPO, "tools", "models"),
             r"C:\Users\Camden\Documents\Default Project\godot-build\tools\models",
             os.path.join(os.path.expanduser("~"), ".cache", "hula-models")]
    for c in cands:
        if c and os.path.exists(os.path.join(c, "es_MX-claude-high.onnx")):
            return c
    return cands[1]


MODELS = _find_models()
REC = os.path.join(HERE, "rec")
SR = 44100
R = np.random.default_rng(30)


def log(m):
    print("AUTORI_AUDIO " + m)
    sys.stdout.flush()


# ---------------------------------------------------------------- synth helpers
def T(d):
    return np.arange(int(SR * d)) / SR


def noise(d):
    return R.standard_normal(int(SR * d))


def filt(x, lo=None, hi=None, o=2):
    if lo:
        x = sosfilt(butter(o, lo, "highpass", fs=SR, output="sos"), x)
    if hi:
        x = sosfilt(butter(o, min(hi, SR * .45), "lowpass", fs=SR, output="sos"), x)
    return x


def sweep(f0, f1, d, k=1.0):
    u = (T(d) / d) ** k
    return np.sin(2 * np.pi * np.cumsum(f0 * (f1 / f0) ** u) / SR)


def env(d, a=.002, dec=.1):
    t = T(d)
    return np.minimum(t / a, 1) * np.exp(-np.maximum(t - a, 0) / dec)


def hump(d, p=.45, w=2.0):
    u = T(d) / d
    return np.where(u < p, u / p, (1 - u) / (1 - p)) ** w


def movingband(d, f0, f1, q=.5):
    n = noise(d)
    out = np.zeros_like(n)
    B = 14
    e = np.linspace(0, len(n), B + 1).astype(int)
    w = 900
    for i in range(B):
        f = f0 * (f1 / f0) ** ((i + .5) / B)
        s = filt(n, f * (1 - q * .6), f * (1 + q))
        m = np.zeros_like(n)
        m[e[i]:e[i + 1]] = 1
        m = np.convolve(m, np.hanning(w) / np.hanning(w).sum(), "same")
        out += s * m
    return out


def mix(*a):
    n = max(int(o * SR) + len(x) for x, o in a)
    y = np.zeros(n)
    for x, o in a:
        i = int(o * SR)
        if i < 0:
            x = x[-i:]
            i = 0
        j = min(n, i + len(x))
        y[i:j] += x[:j - i]
    return y


def drive(x, k):
    return np.tanh(x * k) / np.tanh(k)


def room(x, d=.25, w=.16, hi=5000):
    h = noise(d) * np.exp(-T(d) / (d * .28))
    h = filt(h, 200, hi)
    h /= np.sqrt((h ** 2).sum())
    y = w * fftconvolve(x, h)
    y[:len(x)] += x
    return y


def rec(n, k=1.0, d=None):
    x = sf.read(f"{REC}/{n}.flac")[0]
    if k != 1.0:
        x = np.interp(np.arange(0, len(x) - 1, k), np.arange(len(x)), x)
    if d and len(x) > d * SR:
        x = x[:int(d * SR)].copy()
        f = int(len(x) * .35)
        x[-f:] *= np.linspace(1, 0, f) ** 1.5
    return x


def bell(f, d, dec):
    t = T(d)
    return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (dec * q)) for r, a, q in
               [(1, 1, 1), (2.01, .5, .6), (2.98, .35, .4), (5.1, .2, .22), (7.3, .12, .12)])


def trumpet(f, d, amp=1.0, vib=5.6, slide_from=None, decay=0.0, bright=1.0):
    """Mariachi trumpet tone: harmonic stack with brass formant, lip attack, delayed vibrato."""
    t = T(d)
    fc = np.full_like(t, float(f))
    if slide_from:
        fc = f * (1.0 + (slide_from / f - 1.0) * np.exp(-t / 0.018))
    fc = fc * (1.0 + 0.007 * np.sin(2 * np.pi * vib * t) * np.clip((t - 0.06) / 0.14, 0, 1))
    ph = 2 * np.pi * np.cumsum(fc) / SR
    y = np.zeros_like(t)
    for n in range(1, 14):
        if n * f > 0.44 * SR:
            break
        a = 1.0 / n ** 1.2 * (1.0 + 0.9 * math.exp(-((n * f - 1700.0) / 900.0) ** 2))
        a *= 1.0 + (bright - 1.0) * 0.3 * (n - 1)
        y += a * np.sin(n * ph + 0.13 * n)
    y += filt(noise(d), 1400, 4200) * 0.035
    y = filt(y, 200, 4200 + 1400 * (bright - 1.0))
    a = np.minimum(t / 0.02, 1.0) * np.minimum((d - t) / 0.05, 1.0)
    if decay:
        a = a * np.exp(-np.maximum(t - 0.05, 0) / decay)
    return y * a * amp


def nylon(f, d, gain=1.0, bright=1.0, decay=1.1):
    """A plucked nylon string (additive, inharmonic, fast-fading upper partials)."""
    t = T(d)
    y = np.zeros_like(t)
    for n in range(1, 16):
        fn = f * n * math.sqrt(1 + 0.00035 * n * n)
        if fn > 0.44 * SR:
            break
        a = (0.72 ** n) * (1.2 if n == 1 else 1.0)
        a *= 1.0 + (bright - 1.0) * 0.25 * n
        dec = decay / (1 + 0.6 * (n - 1) ** 1.3)
        y += a * np.sin(2 * np.pi * fn * t + 0.2 * n) * np.exp(-t / dec)
    y *= np.minimum(t / 0.003, 1.0)
    c = filt(noise(min(d, 0.035)), 1500, 6000) * np.exp(-T(min(d, 0.035)) / 0.006) * 0.07
    y[:len(c)] += c
    return y * gain * 0.23


def strum(freqs, d, spread=0.016, gain=1.0, bright=1.0, decay=1.1, down=True):
    order = list(freqs if down else reversed(freqs))
    parts = []
    for i, f in enumerate(order):
        parts.append((nylon(f, d, gain, bright, decay - 0.05 * i), i * spread))
    return mix(*parts)


def maraca(d, gain=1.0, sharp=.008, dec=.05, hi=9500):
    return filt(noise(d), 3800, hi) * env(d, .003, dec) * sharp / .008 * gain * .35


def shake(d, n=6, rate=15.0, gain=1.0):
    out = np.zeros(int(SR * d) + 1)
    step = 1.0 / rate
    for i in range(n):
        o = int(i * step * SR)
        m = maraca(.09, gain * (1.0 if i % 2 == 0 else .6), dec=.035)
        e = min(len(out), o + len(m))
        out[o:e] += m[:e - o]
    return out


CH = {
    "D": [146.83, 220.0, 293.66, 369.99, 440.0],
    "G": [98.0, 146.83, 196.0, 246.94, 293.66],
    "A7": [110.0, 164.81, 220.0, 261.63, 329.63],
    "Am": [110.0, 164.81, 220.0, 261.63, 329.63],
    "Dm": [146.83, 220.0, 293.66, 349.23, 440.0],
    "Em": [82.41, 123.47, 164.81, 196.0, 246.94],
}


def mex_room(x, d=.45, w=.22, hi=5200):
    return room(x, d, w, hi)


def tame(x, peak=.9):
    x = x / (np.abs(x).max() + 1e-9)
    return (x * peak).astype(np.float32)


def cut(x, thr=1e-3, fade=400):
    idx = np.nonzero(np.abs(x) > thr * np.abs(x).max())[0]
    if len(idx):
        x = x[:idx[-1] + 1].copy()
    f = min(len(x) // 4, fade)
    if f > 0:
        x[-f:] *= np.linspace(1, 0, f)
    return x


# ---------------------------------------------------------------- Piper voice
_voices = {}


def piper(text, length_scale=1.0, noise_scale=0.667, noise_w=0.8, voice="es_MX-claude-high"):
    from piper.voice import PiperVoice
    from piper import SynthesisConfig
    if voice not in _voices:
        _voices[voice] = PiperVoice.load(os.path.join(MODELS, voice + ".onnx"),
                                         config_path=os.path.join(MODELS, voice + ".onnx.json"), use_cuda=False)
    cfg = SynthesisConfig(length_scale=length_scale, noise_scale=noise_scale, noise_w_scale=noise_w)
    chunks = list(_voices[voice].synthesize(text, syn_config=cfg))
    if not chunks:
        raise RuntimeError("piper: no audio for " + text)
    sr = chunks[0].sample_rate
    x = np.concatenate([c.audio_float_array for c in chunks]).astype(np.float64)
    return x, sr


def voice_fx(x, sr, pitch=1.05, sat=1.3, wet=.10, hi=6200, ls_trim=True):
    """22 kHz mono Piper float -> 44.1 kHz chesty vaquero: pitch down, trim, EQ, saturate, tiny room."""
    # sample-rate conversion to SR by interpolation
    n = int(len(x) / sr * SR)
    y = np.interp(np.arange(n) * (sr / SR), np.arange(len(x)), x)
    if pitch != 1.0:      # slower = lower pitch + slightly longer (formants drop with it: bigger chest)
        m = int(len(y) / pitch)
        y = np.interp(np.arange(m) * pitch, np.arange(len(y)), y)
    y = y - y.mean()
    y = filt(y, 75, hi)
    # gentle chest + presence
    y = y + 0.30 * filt(y, 150, 380)
    y = y + 0.35 * filt(y, 2200, 4200)
    if ls_trim:
        # frame RMS gate: drop leading / trailing silence
        hop = int(SR * .004)
        nf = len(y) // hop
        e = np.array([np.sqrt(np.mean(y[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(nf)])
        idx = np.nonzero(e > e.max() * .035)[0]
        if len(idx):
            a = max(0, idx[0] * hop - int(.012 * SR))
            b = min(len(y), (idx[-1] + 2) * hop)
            y = y[a:b].copy()
    y = y / (np.abs(y).max() + 1e-9)
    y = drive(y * sat, 1.6)
    y = filt(y, 70, hi)
    fi = int(.006 * SR)
    fo = int(.03 * SR)
    y[:fi] *= np.linspace(0, 1, fi)
    y[-fo:] *= np.linspace(1, 0, fo)
    if wet:
        y = room(y, .20, wet, 4200)[:len(y) + int(.12 * SR)]
    return y


# ---------------------------------------------------------------- SoulX voice takes
# AUTORI's own voice: VocalSet male3 row_straight (unique baritone; not the m9 Jeff/chili vaquero).
# Takes live in a SoulX output dir; override with --voice-dir or AUTORI_SOULX_DIR.
def _voice_dirs():
    return [c for c in (os.environ.get("AUTORI_SOULX_DIR", ""), r"E:\hula-render\work\autori_soulx\out_s1",
                        os.path.join(HERE, "soulx_out")) if c and os.path.isdir(c)]


# text, gain, wet
VOICE = {
    "autori_v_taunt": ("\u00a1Ol\u00e9, ol\u00e9 y ol\u00e9!", .95, .12),
    "autori_v_taunt_2": ("\u00a1\u00c1ndale, vaquero! \u00bfEso es todo?", .95, .12),
    "autori_v_taunt_3": ("\u00a1Ay, ay, ay! \u00a1Viva el charro!", .95, .12),
    "autori_v_ole": ("\u00a1Ol\u00e9!", .95, .12),
    "autori_v_besito": ("\u00a1Un besito!", .95, .10),
    "autori_v_arriba": ("\u00a1Arriba!", .95, .12),
    "autori_v_ijole": ("\u00a1H\u00edjole!", .95, .10),
    "autori_v_upa": ("\u00a1\u00dapa!", .95, .10),
    "autori_v_aguas": ("\u00a1Aguas!", .95, .12),
    "autori_v_ay": ("\u00a1Ay!", .92, .08),
    "autori_v_ay_2": ("\u00a1Uy!", .92, .08),
    "autori_v_ay_3": ("\u00a1Ay, ay, ay!", .92, .10),
    "autori_v_ko": ("\u00a1Aaaaay!", .95, .16),
    "autori_v_win": ("\u00a1Viva! \u00a1Soy el rey del rodeo!", .92, .12),
    "autori_v_lose": ("Ay... me ganaste, compadre.", .85, .14),
}
# old Piper voice parameters (text, length_scale, pitch, gain, wet), only with --piper
VOICE_PIPER = {
    # taunts (voice takes; a short guitar strum is prepended in build())
    "autori_v_taunt": ("\u00a1Ol\u00e9, ol\u00e9 y ol\u00e9!", 1.0, 1.05, .95, .12),
    "autori_v_taunt_2": ("\u00a1\u00c1ndale, vaquero! \u00bfEso es todo?", 0.98, 1.05, .95, .12),
    "autori_v_taunt_3": ("\u00a1Ay, ay, ay! \u00a1Viva el charro!", 1.02, 1.05, .95, .12),
    # move shouts
    "autori_v_ole": ("\u00a1Ol\u00e9!", 1.18, 1.08, .95, .12),
    "autori_v_besito": ("\u00a1Un besito!", 1.08, 1.05, .95, .10),
    "autori_v_arriba": ("\u00a1Arriba!", 1.12, 1.08, .95, .12),
    "autori_v_ijole": ("\u00a1H\u00edjole!", 1.10, 1.07, .95, .10),
    "autori_v_upa": ("\u00a1\u00dapa!", 1.18, 1.08, .95, .10),
    "autori_v_aguas": ("\u00a1Aguas!", 1.12, 1.05, .95, .12),
    # reactions
    "autori_v_ay": ("\u00a1Ay!", 1.20, 1.12, .92, .08),
    "autori_v_ay_2": ("\u00a1Uy!", 1.22, 1.12, .92, .08),
    "autori_v_ay_3": ("\u00a1Ay, ay, ay!", 1.08, 1.12, .92, .10),
    "autori_v_ko": ("\u00a1Aaaaay!", 1.45, 1.12, .95, .16),
    # win / lose words (layered under the stings)
    "autori_v_win": ("\u00a1Viva! \u00a1Soy el rey del rodeo!", 1.04, 1.05, .92, .12),
    "autori_v_lose": ("Ay... me ganaste, compadre.", 1.10, 1.04, .85, .14),
}


def soulx_fx(x, sr, gain=1.0, wet=.12, sat=1.25, hi=9000):
    """24 kHz SoulX-Singer take -> 44.1 kHz fighting-game vaquero line: trim, chest/presence EQ, light drive, room."""
    n = int(len(x) / sr * SR)
    y = np.interp(np.arange(n) * (sr / SR), np.arange(len(x)), x).astype(np.float64)
    y = y - y.mean()
    y = filt(y, 75, hi)
    y = y + 0.22 * filt(y, 150, 380)
    y = y + 0.25 * filt(y, 2200, 4200)
    hop = int(SR * .004)
    nf = len(y) // hop
    e = np.array([np.sqrt(np.mean(y[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(nf)])
    idx = np.nonzero(e > e.max() * .03)[0]
    if len(idx):
        a = max(0, idx[0] * hop - int(.010 * SR))
        b = min(len(y), (idx[-1] + 2) * hop)
        y = y[a:b].copy()
    y = y / (np.abs(y).max() + 1e-9)
    y = drive(y * sat, 1.5)
    y = filt(y, 70, hi)
    fi = int(.006 * SR)
    fo = int(.03 * SR)
    y[:fi] *= np.linspace(0, 1, fi)
    y[-fo:] *= np.linspace(1, 0, fo)
    if wet:
        y = room(y, .20, wet, 4200)[:len(y) + int(.12 * SR)]
    return y * gain


def build_voice(raw_dir, voice_dir=None, use_piper=False):
    out = {}
    if use_piper:
        for name, (text, ls, pitch, gain, wet) in VOICE_PIPER.items():
            x, sr = piper(text, length_scale=ls)
            y = voice_fx(x, sr, pitch=pitch, wet=wet)
            out[name] = y * gain
            log(f"voice {name} (piper): {len(y) / SR:.2f}s  {text!r}")
    else:
        dirs = [voice_dir] if voice_dir else _voice_dirs()
        for name, (text, gain, wet) in VOICE.items():
            src = next((os.path.join(d, name + ".wav") for d in dirs if os.path.isfile(os.path.join(d, name + ".wav"))), None)
            if not src:
                raise SystemExit("missing SoulX take %s.wav (looked in %s) - run soulx_meta_autori.py then soulx_run.py, or pass --voice-dir" % (name, dirs))
            x, sr = sf.read(src, dtype="float64")
            if x.ndim > 1:
                x = x.mean(axis=1)
            y = soulx_fx(x, sr, gain=gain, wet=wet)
            out[name] = y
            log(f"voice {name}: {len(y) / SR:.2f}s  {text!r}  <- {src}")
    # saved raw wav for reference / QA
    if raw_dir:
        os.makedirs(raw_dir, exist_ok=True)
        for name, y in out.items():
            sf.write(os.path.join(raw_dir, name + ".wav"), (y / (np.abs(y).max() + 1e-9) * .9).astype(np.float32), SR)
    return out


def render_soulx(work, voice_dir, steps=16, cfg=3.0, seed=12306):
    """Make prompt/targets if missing, then run tools/pillar_audio/soulx_run.py (SoulX venv) into voice_dir."""
    os.makedirs(work, exist_ok=True)
    if not os.path.isfile(os.path.join(work, "prompt.json")) or not os.path.isdir(os.path.join(work, "targets")):
        subprocess.run([sys.executable, os.path.join(HERE, "soulx_meta_autori.py"), work], check=True)
    py = os.environ.get("SOULX_PY") or r"E:\hula-render\soulx\venv\Scripts\python.exe"
    env = dict(os.environ)
    env.setdefault("SOULX_REPO", r"E:\hula-render\soulx\repo")
    env.setdefault("SOULX_MODEL", r"E:\hula-render\soulx\model\model.pt")
    cmd = [py, os.path.join(REPO, "tools", "pillar_audio", "soulx_run.py"),
           "--prompt_wav", os.path.join(work, "prompt.wav"), "--prompt_meta", os.path.join(work, "prompt.json"),
           "--targets", os.path.join(work, "index.json"), "--target_dir", os.path.join(work, "targets"),
           "--out_dir", voice_dir, "--n_steps", str(steps), "--cfg", str(cfg), "--seed", str(seed)]
    log("soulx render: " + " ".join(cmd))
    subprocess.run(cmd, check=True, env=env)


# ---------------------------------------------------------------- SFX & stings
def build_sfx(V):
    O = {}
    # ---- neutral X: Diva Spotlight Flash -> camera flash + short trumpet "ta-d\u00e1"
    flash = mix(
        (movingband(.10, 900, 5200, .6) * hump(.10, .7, 1.5) * .35, 0.0),
        (filt(noise(.07), 3200, 12000) * env(.07, .001, .016), 0.10),
        (bell(1318.5, .42, .11) * .32, 0.11),
        (bell(1975.5, .36, .09) * .22, 0.15),
        (bell(2637.0, .30, .08) * .16, 0.19),
        (trumpet(440.0, .13, .55, slide_from=415.0), 0.03),
        (trumpet(587.33, .30, .62, slide_from=555.0, decay=.12), 0.15),
    )
    O["autori_flash"] = mex_room(flash, .5, .16)

    # ---- side X: Blown Heart Kiss -> "mwah" pop + rising sparkle
    pop = sweep(360, 980, .05, .6) * env(.05, .002, .012) * .8
    lip = filt(noise(.045), 500, 3200) * env(.045, .001, .009) * .55
    slurp = movingband(.13, 1400, 3200, .7) * hump(.13, .3, 1.4) * .28
    kiss = mix((pop, 0.0), (lip, 0.0), (slurp, 0.03),
               (bell(1568.0, .32, .10) * .30, 0.11), (bell(2093.0, .30, .09) * .24, 0.15),
               (bell(3136.0, .26, .07) * .18, 0.20), (sweep(1800, 3600, .16) * env(.16, .05, .05) * .10, 0.06))
    O["autori_kiss"] = room(kiss, .32, .18)

    # ---- up X: Disco Confetti Cannon-Vault -> cannon thoomp, confetti fwoosh, trumpet rip
    cannon = mix(
        (rec("boom_1", 1.05, .55), 0.0),
        (sweep(150, 46, .32, .4) * env(.32, .003, .085) * .85, 0.0),
        (movingband(.34, 420, 2800, .8) * hump(.34, .18, 1.6) * .55, 0.02),
        (filt(noise(.10), 2500, 11000) * env(.10, .001, .02) * .45, 0.02),
        (trumpet(293.66, .11, .60, slide_from=415.3), 0.05),
        (trumpet(440.0, .11, .62, slide_from=523.25), 0.15),
        (trumpet(587.33, .11, .66, slide_from=659.25), 0.25),
        (trumpet(880.0, .44, .72, decay=.16), 0.35),
        (bell(2349.3, .30, .08) * .18, 0.13), (bell(2637.0, .30, .08) * .18, 0.21),
        (bell(3136.0, .34, .09) * .20, 0.30), (bell(3520.0, .34, .09) * .18, 0.38),
        (shake(.42, 7, 17.0, .8), 0.05),
    )
    O["autori_cannon"] = mex_room(cannon, .55, .20)

    # ---- down X: Turd Drop & Stink Cloud -> wet plop + squelch + cheeky muted fall
    plop = mix(
        (sweep(230, 72, .22, .5) * env(.22, .004, .06) * .9, 0.0),
        (filt(noise(.09), 300, 1600) * env(.09, .002, .022) * .55, 0.0),
        (rec("splat_1", .92, .30) * .85, 0.03),
        (rec("slap_wet", .9, .12) * .5, 0.05),
        (sweep(560, 300, .10, 1.0) * hump(.10, .5, 1.5) * .35, 0.10),
        (sweep(340, 120, .38, 1.2) * hump(.38, .25, 1.2) * .30, 0.20),
        (sweep(360, 220, .24, .8), 0.30), (sweep(320, 180, .24, .8), 0.56),
        (trumpet(220.0, .38, .35, bright=.45, decay=.22), 0.30),
        (trumpet(196.0, .54, .38, bright=.42, decay=.30), 0.56),
    )
    O["autori_turd"] = mex_room(filt(plop, 45, 7000), .35, .14)

    # ---- fsmash: Dramatic Hip Bump -> heavy hip thud + leather slap + guitar "chank"
    hip = mix(
        (sweep(190, 52, .24, .38) * env(.24, .003, .075) * 1.0, 0.0),
        (rec("punch_m2", .9, .22) * .80, 0.0),
        (rec("slap_wet", .82, .18) * .55, 0.01),
        (movingband(.16, 300, 1500, .6) * hump(.16, .3, 1.2) * .35, -0.02),
        (strum(CH["D"], .50, .012, .95, 1.15, .55), 0.015),
        (filter_med := filt(noise(.05), 1800, 5000) * env(.05, .001, .012) * .30, 0.015),
    )
    O["autori_hip"] = room(drive(hip, 1.5), .28, .16)

    # ---- dsmash: Stiletto Stomp -> heel clack then heavy stomp + low guitar boom + maraca rattle
    stomp = mix(
        (filt(noise(.035), 1800, 6500) * env(.035, .0008, .007) * .85, 0.0),
        (sweep(1250, 720, .05, .5) * env(.05, .001, .012) * .35, 0.0),
        (sweep(130, 40, .36, .4) * env(.36, .003, .11) * 1.0, 0.045),
        (rec("land", .85, .35) * .75, 0.045),
        (rec("boom_2", .8, .45) * .55, 0.045),
        (rec("kick_1", .8, .25) * .35, 0.05),
        (nylon(82.41, .9, .9, .8, 1.1) * .5, 0.045),
        (nylon(110.0, .8, .6, .8, .9) * .35, 0.058),
        (shake(.34, 6, 18.0, .7), 0.07),
    )
    O["autori_stomp"] = room(drive(stomp, 1.6), .40, .20)

    # ---- usmash / dair: Stiletto kick -> fast whip whoosh + heel clack + hem swish
    kick = mix(
        (movingband(.16, 650, 3900, .8) * hump(.16, .52, 1.8) * .75, 0.0),
        (movingband(.10, 2200, 5200, .9) * hump(.10, .3, 1.6) * .35, 0.05),
        (filt(noise(.03), 2200, 7500) * env(.03, .0008, .006) * .55, 0.075),
        (sweep(1500, 900, .04, .5) * env(.04, .001, .010) * .22, 0.075),
        (rec("jacket_2", 1.25, .18) * .45, 0.02),
    )
    O["autori_kick"] = room(kick, .22, .14)

    # ---- tilts / dash attack: glove slap -> crisp leather smack + muted guitar pluck
    slap = mix(
        (filt(noise(.045), 1400, 5200) * env(.045, .0008, .011) * .95, 0.0),
        (rec("slap_wet", .95, .16) * .85, 0.004),
        (rec("smack_1", 1.05, .14) * .55, 0.0),
        (nylon(293.66, .22, .5, 1.1, .16), 0.012),
    )
    O["autori_slap"] = room(slap, .20, .13)

    # ---- win sting: mariachi fanfare (D major) + "¡Viva! ¡Soy el rey del rodeo!"
    win = np.zeros(int(SR * 2.9))
    win = mix(
        (win, 0.0),
        (shake(.75, 10, 14.0, 1.0), 0.0),
        (strum(CH["D"], 1.0, .014, 1.0, 1.15, 1.0), 0.0),
        (strum(CH["G"], .9, .014, .85, 1.1, .8), 0.40),
        (strum(CH["A7"], .8, .014, .85, 1.1, .7), 0.66),
        (strum(CH["D"], 1.9, .013, 1.15, 1.2, 1.5), 0.88),
        (nylon(73.42, 1.2, 1.0, .9, 1.3), 0.88),
        # lead trumpet: da-da-da DAA (with pickup)
        (trumpet(440.0, .10, .62, slide_from=415.0), 0.04),
        (trumpet(587.33, .10, .66, slide_from=554.0), 0.15),
        (trumpet(739.99, .10, .70, slide_from=698.0), 0.26),
        (trumpet(880.0, .28, .82, decay=.28), 0.38),
        (trumpet(739.99, .10, .72, decay=.2), 0.66),
        (trumpet(880.0, .10, .78, decay=.2), 0.76),
        (trumpet(1174.66, .62, .92, decay=.42), 0.88),
        # harmony trumpet a third/fifth below
        (trumpet(293.66, .10, .46, slide_from=277.0), 0.04),
        (trumpet(369.99, .10, .50, slide_from=349.0), 0.15),
        (trumpet(493.88, .10, .54, slide_from=466.0), 0.26),
        (trumpet(587.33, .28, .62, decay=.28), 0.38),
        (trumpet(493.88, .10, .55, decay=.2), 0.66),
        (trumpet(587.33, .10, .60, decay=.2), 0.76),
        (trumpet(739.99, .62, .72, decay=.42), 0.88),
        (trumpet(440.0, .62, .45, decay=.40), 0.88),
        # voice over the held chord (SoulX line is ~3 s: enter on the fanfare's held D)
        (V["autori_v_win"] * .80, 0.62),
    )
    win = mex_room(win, .75, .22)
    O["autori_win"] = drive(win / np.abs(win).max() * 1.15, 1.4)

    # ---- lose sting: "Ay... me ganaste, compadre." then sad trumpet wah-wah-wah-waaah + minor strum
    lose = np.zeros(int(SR * 4.0))
    v0 = len(V["autori_v_lose"]) / SR
    t_sad = max(1.05, v0 + 0.12)
    wah = []
    for i, (f, d, bend) in enumerate([(369.99, .34, None), (349.23, .34, None), (329.63, .34, None), (293.66, 1.05, 261.63)]):
        tt = T(d)
        x = trumpet(f, d, 1.0, vib=6.0, bright=.62, decay=.9)
        if bend:
            x *= 1.0 + 0.0 * tt
            gl = 1.0 + (bend / f - 1.0) * np.clip((tt - d * .45) / (d * .45), 0, 1)
            ph = 2 * np.pi * np.cumsum(f * gl * (1 + 0.012 * np.sin(2 * np.pi * 5.5 * tt))) / SR
            x = sum((1.0 / n ** 1.2) * np.sin(n * ph + 0.13 * n) for n in range(1, 9))
            x = filt(x, 200, 1500)
            x *= np.minimum(tt / .03, 1.0) * np.minimum((d - tt) / .25, 1.0) * (1.0 - .35 * tt / d)
        else:
            x = filt(x, 200, 1250) * np.minimum(tt / .03, 1.0) * np.minimum((d - tt) / .04, 1.0)
        wah.append((x, .30))
    parts = [(V["autori_v_lose"] * .82, 0.0),
             (strum(CH["Am"], .9, .020, .55, .8, .8), t_sad - 0.02),
             (strum(CH["Dm"], 1.5, .022, .60, .75, 1.2), t_sad + 1.02)]
    parts += [(w[0], t_sad + i * .35) for i, w in enumerate(wah)]
    lose = mix(*parts)
    lose = mex_room(lose, .55, .18)
    O["autori_lose"] = lose / np.abs(lose).max() * .9

    return O


SOULX_WORK = r"E:\hula-render\work\autori_soulx"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "godot", "hula", "audio", "fight"))
    ap.add_argument("--raw", default=os.path.join(os.environ.get("TEMP", "."), "opencode", "autori_audio_raw"))
    ap.add_argument("--voice-dir", default=None, help="SoulX take folder (default: %s\\out_s1)" % SOULX_WORK)
    ap.add_argument("--work", default=SOULX_WORK, help="SoulX work dir (prompt, targets, takes)")
    ap.add_argument("--render", action="store_true", help="render missing SoulX takes first (venv + model required)")
    ap.add_argument("--steps", type=int, default=16)
    ap.add_argument("--seed", type=int, default=12306)
    ap.add_argument("--piper", action="store_true", help="use the old Piper es_MX voice instead of SoulX takes")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    voice_dir = a.voice_dir or os.path.join(a.work, "out_s1")
    if a.render and not a.piper:
        render_soulx(a.work, voice_dir, steps=a.steps, seed=a.seed)
    V = build_voice(a.raw, voice_dir=voice_dir, use_piper=a.piper)
    O = build_sfx(V)
    # taunt takes: short D strum lead-in, then the voice line, each with a different little flourish
    for i, k in enumerate(["autori_v_taunt", "autori_v_taunt_2", "autori_v_taunt_3"]):
        lead = strum(CH["D" if i == 0 else ("G" if i == 2 else "A7")], .36, .014, .55, 1.1, .3)
        m = maraca(.09, .6, dec=.03)
        m2 = maraca(.09, .4, dec=.03)
        t = mix((m, 0.0), (lead, 0.01), (m2, 0.115), (V[k] * .95, 0.21))
        O[k] = mex_room(t / (np.abs(t).max() + 1e-9), .45, .12)
    for k, y in V.items():
        if k not in ("autori_v_win", "autori_v_lose") and k not in O:
            O[k] = y
    # too-hot or too-quiet guard: normalise peaks, verify not silent
    tot = 0
    for n in sorted(O):
        x = cut(np.asarray(O[n], dtype=np.float64))
        pk = float(np.abs(x).max())
        if pk < 1e-6:
            raise SystemExit("silent sound: " + n)
        x = x / pk * (.95 if n in ("autori_win", "autori_lose") else .88)
        p = os.path.join(a.out, n + ".ogg")
        sf.write(p, x.astype(np.float32), SR, format="OGG", subtype="VORBIS")
        tot += os.path.getsize(p)
        rms = 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
        log(f"{n}: {len(x) / SR:.2f}s rms {rms:.0f}dB {os.path.getsize(p) // 1024}KB")
    log(f"wrote {len(O)} files, {tot // 1024} KB -> {a.out}")


if __name__ == "__main__":
    main()

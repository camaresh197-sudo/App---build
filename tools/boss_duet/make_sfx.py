"""Synthesised toilet one-shots for the boss fight's "Jeff shit his pants today" (Wren v37).

User: "With shitting sound effects". Written from scratch (no samples), so there is nothing to credit:
  sfx_fart.ogg   a long wet sputtering fart: a pulse train at a wobbling 60-120 Hz (the sphincter's flap rate)
                 through two body resonances, with bubbly noise on top and sputtering gaps toward the end
  sfx_plop.ogg   one turd landing in the pants: a bubble "bloop" (a sine falling 700 -> 180 Hz) over a low thump
  sfx_splat.ogg  a turd hitting the stage: a wet low-passed noise slap, a thump and a few crackles

  python3 tools/boss_duet/make_sfx.py godot/hula/audio      (needs numpy, scipy and ffmpeg)
"""
import os, subprocess, sys, tempfile, wave
import numpy as np
from scipy.signal import butter, lfilter, iirpeak

SR = 44100
rng = np.random.default_rng(37)

def bp(x, f, q):
    b, a = iirpeak(f, q, fs=SR)
    return lfilter(b, a, x)
def lp(x, f, order=2):
    b, a = butter(order, f, "low", fs=SR)
    return lfilter(b, a, x)
def hp(x, f, order=2):
    b, a = butter(order, f, "high", fs=SR)
    return lfilter(b, a, x)
def smooth_noise(n, every):
    """a random walk sampled every `every` samples and eased between: a slow wobble in -1..1"""
    k = n // every + 2
    pts = np.cumsum(rng.normal(0, 0.45, k)); pts = np.tanh(pts / 2)
    return np.interp(np.arange(n), np.arange(k) * every, pts)

def fart(secs=1.25):
    n = int(SR * secs); t = np.arange(n) / SR
    f0 = 92 * (1 - 0.25 * t / secs) * (1 + 0.22 * smooth_noise(n, 1800)) + 30 * np.exp(-t / 0.05)   # a rip up front
    ph = np.cumsum(2 * np.pi * f0 / SR)
    pulse = np.maximum(0, np.sin(ph)) ** 6 * (1 + 0.35 * rng.standard_normal(n) * (np.sin(ph) > 0.7))
    body = 1.0 * bp(pulse, 240, 2.5) + 0.7 * bp(pulse, 560, 3.5) + 0.25 * bp(pulse, 1250, 5)
    wet = bp(rng.standard_normal(n), 900, 1.2) * (0.5 + 0.5 * np.maximum(0, smooth_noise(n, 600)))   # bubbling
    x = body / np.abs(body).max() + 0.18 * wet / np.abs(wet).max()
    env = np.minimum(1, t / 0.015) * np.minimum(1, (secs - t) / 0.12) * (0.85 + 0.15 * np.sin(2 * np.pi * 7 * t))
    gate = np.ones(n)                         # the sputter: short gaps, closer together toward the end
    s = 0.55
    while s < secs - 0.1:
        g0 = int(s * SR); gl = int(rng.uniform(0.02, 0.05) * SR)
        ramp = np.linspace(1, 0, min(200, gl // 2))
        gate[g0:g0 + len(ramp)] = ramp; gate[g0 + len(ramp):g0 + gl] = 0
        gate[g0 + gl:g0 + gl + len(ramp)] = ramp[::-1]
        s += rng.uniform(0.08, 0.16) * (1.3 - (s / secs))
    x = lp(x * env * gate, 2200, 4)
    return x

def plop(secs=0.45):
    n = int(SR * secs); t = np.arange(n) / SR
    f = 180 + 520 * np.exp(-t / 0.035)
    bub = np.sin(np.cumsum(2 * np.pi * f / SR)) * np.exp(-t / 0.07)
    thump = np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.05)
    squish = lp(rng.standard_normal(n), 1400) * np.exp(-t / 0.03) * 0.6
    return bub + 0.9 * thump + squish

def splat(secs=0.55):
    n = int(SR * secs); t = np.arange(n) / SR
    slap = lp(rng.standard_normal(n), 2600, 4) * np.exp(-t / 0.06)
    thump = np.sin(2 * np.pi * (55 + 40 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.07)
    crk = np.zeros(n)
    for _ in range(9):                        # wet bits landing after
        c0 = int(rng.uniform(0.04, 0.35) * SR); cl = int(0.012 * SR)
        crk[c0:c0 + cl] += rng.standard_normal(cl) * np.exp(-np.arange(cl) / (0.003 * SR)) * rng.uniform(0.2, 0.5)
    return 1.1 * slap + 0.9 * thump + bp(crk, 1500, 1.5)

def write(x, path, peak=0.89):
    x = hp(x, 35)
    x = x / np.abs(x).max() * peak
    tail = int(0.02 * SR); x[-tail:] *= np.linspace(1, 0, tail)
    with tempfile.TemporaryDirectory() as d:
        wv = os.path.join(d, "x.wav")
        with wave.open(wv, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((x * 32767).astype(np.int16).tobytes())
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wv, "-c:a", "libvorbis", "-q:a", "5", path], check=True)
    print("wrote", path, "%.2f s" % (len(x) / SR))

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    write(fart(), os.path.join(out, "sfx_fart.ogg"))
    write(plop(), os.path.join(out, "sfx_plop.ogg"))
    write(splat(), os.path.join(out, "sfx_splat.ogg"))

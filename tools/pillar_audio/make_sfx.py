"""Synthesised SFX for The Pillar of Jeff (numpy only, no samples): 10 one-shots, mono 44.1 kHz OGG Vorbis q5.
Writes godot/hula/audio/sfx_<name>.ogg. Peaks verified on the decoded OGG (<= 0.86).

Usage: python make_sfx.py [OUT_DIR] [name ...]
"""
import os, subprocess, sys, tempfile
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, lfilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "godot", "hula", "audio")
SR = 44100
rng = np.random.default_rng(4242)


def sos(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x)


def hp(x, f, order=2):
    return sos(x, "high", f, order)


def lp(x, f, order=2):
    return sos(x, "low", f, order)


def bp(x, lo, hi, order=2):
    return sos(x, "band", [lo, hi], order)


def tt(n):
    return np.arange(n) / SR


def sweep(f, sr=SR):
    return 2 * np.pi * np.cumsum(f) / sr


def burst_noise(n, lo, hi, decay, attack=0.0005):
    t = tt(n)
    x = bp(rng.standard_normal(n), lo, hi)
    return x * np.minimum(1.0, t / attack) * np.exp(-t / decay)


def partials(n, specs, attack=0.0008):
    """specs: [(freq, amp, decay_s, detune_glide)]"""
    t = tt(n); x = np.zeros(n)
    for f, a, d, gl in specs:
        ff = f * (1.0 + gl * np.exp(-t / 0.03))
        x += a * np.sin(sweep(ff) + rng.uniform(0, 6.28)) * np.exp(-t / d)
    return x * np.minimum(1.0, t / attack)


def thump(n, f0, f1, tau_f, tau_a, drive=1.6, attack=0.001):
    t = tt(n)
    f = f1 + (f0 - f1) * np.exp(-t / tau_f)
    x = np.sin(sweep(f)) * np.exp(-t / tau_a)
    x = np.tanh(drive * x) / np.tanh(drive)
    return x * np.minimum(1.0, t / attack)


def add(buf, t0, x, gain=1.0):
    a = int(t0 * SR); b = min(len(buf), a + len(x))
    if b > a:
        buf[a:b] += x[:b - a] * gain


def norm(x, peak):
    x = hp(x, 30)
    return x / (np.abs(x).max() + 1e-9) * peak


# ---------------------------------------------------------------- the ten sounds
def suitup(secs=0.90):
    n = int(secs * SR); x = np.zeros(n)
    # ratchet clicks, spacing tightening
    for k, t0 in enumerate([0.00, 0.10, 0.19, 0.27, 0.34, 0.40]):
        m = int(0.05 * SR)
        c = burst_noise(m, 1500, 5000, 0.003) * 0.8 + partials(m, [(2900 + 180 * k, 0.5, 0.012, 0.0), (4300 + 250 * k, 0.35, 0.009, 0.0)])
        add(x, t0, c, 0.55 + 0.05 * k)
    # heavy clunk
    m = int(0.30 * SR)
    cl = thump(m, 95, 48, 0.03, 0.075, 1.8) * 1.0 + partials(m, [(410, 0.45, 0.05, 2.2), (760, 0.3, 0.04, 1.6), (1380, 0.22, 0.025, 1.0), (2350, 0.15, 0.018, 0.0)])
    cl += burst_noise(m, 900, 3500, 0.006) * 0.4
    add(x, 0.50, np.tanh(1.4 * cl) * 0.9)
    # rising power hum 0.42-0.90
    m = int(0.48 * SR); t = tt(m); u = t / 0.48
    f = 55.0 * (4.2 ** u)
    ph = sweep(f)
    hum = (np.sin(ph) + 0.45 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph) + 0.12 * np.sin(4 * ph)) * (0.15 + 0.85 * u ** 1.5)
    hum *= 1.0 + 0.1 * np.sin(2 * np.pi * 36 * t)
    hum[-int(0.03 * SR):] *= np.linspace(1, 0, int(0.03 * SR))
    add(x, 0.41, hum, 0.36)
    x[-int(0.02 * SR):] *= np.linspace(1, 0, int(0.02 * SR))
    return norm(x, 0.84)


def charge(secs=0.90):
    n = int(secs * SR); t = tt(n); u = t / secs
    f = 180.0 * (13.0 ** (u ** 1.15))
    ph = sweep(f)
    x = np.sin(ph) + 0.42 * np.sin(2 * ph + 0.4) + 0.22 * np.sin(3 * ph) + 0.30 * np.sin(0.5 * ph)
    trem = 1.0 + 0.16 * np.sin(2 * np.pi * (10.0 + 24.0 * u) * t)
    x *= (0.10 + 0.90 * u ** 1.7) * trem
    # sparkle harmonics coming in with the rise
    x += 0.25 * np.sin(sweep(f * 4.0)) * u ** 2.2 * (0.5 + 0.5 * np.sin(2 * np.pi * 27 * t))
    # airy charge noise
    nz = rng.standard_normal(n)
    # crude rising band: crossfade 3 bands
    b1 = bp(nz, 700, 1800); b2 = bp(nz, 1800, 4500); b3 = bp(nz, 4500, 9000)
    air = b1 * np.clip(1 - u * 3, 0, 1) + b2 * np.clip(1 - np.abs(u - 0.55) * 3.2, 0, 1) + b3 * np.clip((u - 0.55) * 3, 0, 1)
    x += 0.55 * air * (0.15 + 0.85 * u ** 2)
    x = hp(x, 60)
    fi = int(0.005 * SR); x[:fi] *= np.linspace(0, 1, fi)
    x[-int(0.015 * SR):] *= np.linspace(1, 0, int(0.015 * SR))
    return norm(np.tanh(1.3 * x / np.abs(x).max()), 0.84)


def punchfire(secs=1.20):
    n = int(secs * SR); x = np.zeros(n)
    # cartridge charge crack
    add(x, 0.0, burst_noise(int(0.05 * SR), 1600, 6500, 0.004), 0.9)
    add(x, 0.0, thump(int(0.22 * SR), 190, 60, 0.012, 0.05, 2.0), 0.9)
    # low boom
    add(x, 0.015, thump(int(0.75 * SR), 70, 34, 0.06, 0.24, 2.2), 1.15)
    m = int(0.6 * SR)
    add(x, 0.01, np.tanh(2.0 * lp(rng.standard_normal(m), 260, 2) * np.exp(-tt(m) / 0.16)) * 0.8, 0.9)
    # whoosh sweeping 2800 -> 450 Hz, loud in the middle
    m = int(0.85 * SR); t = tt(m); u = t / 0.85
    nz = rng.standard_normal(m + 4096)
    out = np.zeros(m); blk = 256
    for i in range(0, m, blk):
        fc = 2800.0 * (450.0 / 2800.0) ** u[i]
        seg = bp(nz[i:i + blk + 4096], fc / 1.6, fc * 1.6)
        out[i:i + blk] = seg[4096:4096 + len(out[i:i + blk])]
    env = np.sin(np.pi * np.clip(u * 1.05, 0, 1)) ** 1.4
    flap = 1.0 + 0.4 * np.sin(2 * np.pi * 26 * t + 1.5 * np.sin(2 * np.pi * 3.3 * t))
    add(x, 0.06, out * env * flap, 1.25)
    # rocket exhaust hiss fading out
    m = int(0.7 * SR); t = tt(m)
    hiss = hp(rng.standard_normal(m), 3500) * np.minimum(1, t / 0.03) * np.exp(-t / 0.22) * (1 + 0.3 * np.sin(2 * np.pi * 31 * t))
    add(x, 0.22, hiss, 0.22)
    x[-int(0.04 * SR):] *= np.linspace(1, 0, int(0.04 * SR))
    return norm(np.tanh(1.25 * x / np.abs(x).max()), 0.86)


def clank(secs=0.35):
    n = int(secs * SR); x = np.zeros(n)
    m = int(0.33 * SR)
    metal = partials(m, [(415, 0.8, 0.085, 2.2), (742, 0.65, 0.070, 1.6), (1290, 0.5, 0.050, 1.2), (2117, 0.38, 0.036, 0.8),
                         (3290, 0.26, 0.024, 0.0), (4880, 0.16, 0.016, 0.0)])
    metal += thump(m, 160, 90, 0.012, 0.045, 1.6) * 0.8
    metal += burst_noise(m, 1800, 6000, 0.004) * 0.85
    add(x, 0.0, np.tanh(1.5 * metal), 1.0)
    # grip lock: second smaller clack + short scrape
    m2 = int(0.14 * SR)
    add(x, 0.055, np.tanh(1.2 * partials(m2, [(520, 0.6, 0.05, 0.0), (905, 0.5, 0.04, 0.0), (1650, 0.35, 0.025, 0.0)]) + burst_noise(m2, 1400, 4500, 0.003) * 0.45), 0.55)
    m3 = int(0.16 * SR); t = tt(m3)
    add(x, 0.07, bp(rng.standard_normal(m3), 1100, 3200) * (0.6 + 0.4 * np.sin(2 * np.pi * 75 * t)) * np.hanning(m3), 0.22)
    x[-int(0.02 * SR):] *= np.linspace(1, 0, int(0.02 * SR))
    return norm(x, 0.85)


def servo(secs=0.45):
    n = int(secs * SR); t = tt(n); x = np.zeros(n)
    # motor whirr 0 - 0.24 s: geared pulse wave rising
    m = int(0.25 * SR); tm = tt(m); u = tm / 0.25
    f = 85.0 + 75.0 * np.sin(np.pi * u) - 25.0 * u
    ph = sweep(f)
    sq = np.tanh(3.0 * np.sin(ph)) * 0.6 + 0.4 * np.sin(2 * ph) + 0.25 * np.sin(5.02 * ph)
    sq *= 0.65 + 0.35 * np.sin(2 * np.pi * 93 * tm)          # gear teeth AM
    sq = bp(sq, 180, 2600)
    sq *= np.minimum(1, tm / 0.012) * np.clip((0.25 - tm) / 0.03, 0, 1)
    add(x, 0.0, sq, 0.85)
    # scrape 0.20 - 0.43 s
    m2 = int(0.23 * SR); ts = tt(m2); us = ts / 0.23
    nz = bp(rng.standard_normal(m2), 1300, 4200)
    scr = nz * (0.55 + 0.45 * np.sin(2 * np.pi * (88 - 30 * us) * ts + 3 * np.sin(2 * np.pi * 40 * ts)))
    scr *= np.sin(np.pi * np.clip(us * 1.02, 0, 1)) ** 0.8 * (1.0 - 0.5 * us)
    # grit crackle
    cr = np.zeros(m2)
    for _ in range(18):
        c0 = int(rng.uniform(0, 0.8) * m2); ln = int(rng.uniform(0.002, 0.006) * SR)
        cr[c0:c0 + ln] += hp(rng.standard_normal(ln), 2500) * np.exp(-tt(ln) / 0.0015) * rng.uniform(0.3, 1.0)
    add(x, 0.20, scr * 0.8 + cr * 0.5, 0.75)
    x[:int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))
    x[-int(0.03 * SR):] *= np.linspace(1, 0, int(0.03 * SR))
    return norm(np.tanh(1.2 * x / np.abs(x).max()), 0.84)


def boost(secs=0.50):
    n = int(secs * SR); x = np.zeros(n)
    # ignition
    add(x, 0.0, thump(int(0.18 * SR), 150, 65, 0.015, 0.05, 1.8), 0.9)
    add(x, 0.0, burst_noise(int(0.4 * SR), 500, 5200, 0.05, 0.002), 1.0)
    # jet roar with flutter
    m = int(0.48 * SR); t = tt(m)
    roar = bp(rng.standard_normal(m), 140, 1700) * 0.9 + bp(rng.standard_normal(m), 700, 3000) * 0.5
    roar *= np.minimum(1, t / 0.008) * np.exp(-t / 0.13) * (1.0 + 0.45 * np.sin(2 * np.pi * 24 * t + 0.6 * np.sin(2 * np.pi * 5 * t)))
    # jet tonal whine dropping as it bursts
    uw = np.clip(t / 0.3, 0, 1)
    tone = (np.sin(sweep(950 * (0.55 ** uw))) + 0.4 * np.sin(sweep(1900 * (0.55 ** uw)))) * np.exp(-t / 0.10) * (0.5 + 0.5 * np.sin(2 * np.pi * 38 * t))
    add(x, 0.012, roar, 1.05)
    add(x, 0.01, tone, 0.22)
    # airy tail
    add(x, 0.10, hp(rng.standard_normal(int(0.38 * SR)), 3800) * np.exp(-tt(int(0.38 * SR)) / 0.09), 0.35)
    x[-int(0.04 * SR):] *= np.linspace(1, 0, int(0.04 * SR))
    return norm(np.tanh(1.4 * x / np.abs(x).max()), 0.86)


def spark(secs=0.40):
    n = int(secs * SR); x = np.zeros(n)
    # jagged buzz zaps
    for t0, f0, f1, dur, g in [(0.0, 2400, 700, 0.085, 1.0), (0.05, 3100, 1100, 0.05, 0.55), (0.11, 2000, 600, 0.09, 0.8),
                               (0.16, 2800, 900, 0.06, 0.5), (0.21, 1700, 500, 0.10, 0.65)]:
        m = int(dur * SR); t = tt(m); u = t / dur
        f = f0 * (f1 / f0) ** u
        z = np.sin(sweep(f)) + 0.6 * np.sin(sweep(f * 2.01)) + 0.35 * np.sign(np.sin(sweep(f * 0.503)))
        z *= np.exp(-t / (dur * 0.42)) * (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 110 * t)))
        z += burst_noise(m, 2500, 9000, 0.012, 0.0003) * 0.9
        add(x, t0, np.tanh(1.6 * z), 0.75 * g)
    # high crackle grain
    for _ in range(26):
        c0 = rng.uniform(0, 0.32); ln = int(rng.uniform(0.0015, 0.005) * SR)
        add(x, c0, hp(rng.standard_normal(ln), 4000) * np.exp(-tt(ln) / 0.0012), rng.uniform(0.15, 0.45))
    x = hp(x, 180)
    x[-int(0.04 * SR):] *= np.linspace(1, 0, int(0.04 * SR))
    return norm(x, 0.84)


def bonk(secs=0.60):
    n = int(secs * SR); x = np.zeros(n)
    # heavy impact
    add(x, 0.0, thump(int(0.3 * SR), 210, 72, 0.028, 0.085, 2.2), 1.1)
    add(x, 0.0, burst_noise(int(0.08 * SR), 700, 4200, 0.012, 0.0004), 0.8)
    # metal clang
    m = int(0.55 * SR)
    add(x, 0.0, np.tanh(1.3 * partials(m, [(545, 0.6, 0.12, 1.8), (880, 0.5, 0.10, 1.0), (1460, 0.42, 0.075, 0.0),
                                             (2380, 0.3, 0.05, 0.0), (3720, 0.2, 0.035, 0.0)])), 0.7)
    # cartoon spring wobble ("boi-oi-oing"): pitch wobbling around 320 Hz, wobble slowing
    m = int(0.52 * SR); t = tt(m)
    f = 330.0 * (1.0 - 0.28 * (1 - np.exp(-t / 0.25))) * (1.0 + 0.20 * np.exp(-t / 0.16) * np.sin(2 * np.pi * (17.0 - 18.0 * t) * t))
    ph = sweep(f)
    wob = (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)) * np.exp(-t / 0.17) * np.minimum(1, t / 0.004)
    add(x, 0.03, wob, 0.52)
    # little comic ding on top
    add(x, 0.005, partials(int(0.2 * SR), [(2093, 0.35, 0.06, 0.0), (3136, 0.22, 0.045, 0.0)], attack=0.001), 0.45)
    x[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
    return norm(np.tanh(1.25 * x / np.abs(x).max()), 0.86)


def block(secs=0.40):
    n = int(secs * SR); x = np.zeros(n)
    # shield "bwong": inharmonic bowl partials with a small up-bend (energy absorption)
    m = int(0.36 * SR); t = tt(m)
    bw = np.zeros(m)
    for f, a, d, bend in [(286, 1.0, 0.13, -0.18), (432, 0.7, 0.11, -0.12), (655, 0.55, 0.08, 0.15), (980, 0.4, 0.06, 0.22), (1470, 0.25, 0.04, 0.2)]:
        ff = f * (1.0 + bend * (1 - np.exp(-t / 0.045)))
        bw += a * np.sin(sweep(ff)) * np.exp(-t / d)
    bw *= np.minimum(1, t / 0.0015)
    add(x, 0.0, np.tanh(1.4 * bw), 0.85)
    # bright deflect ping
    add(x, 0.0, partials(int(0.25 * SR), [(2637, 0.6, 0.075, 0.0), (3951, 0.45, 0.055, 0.0), (5274, 0.25, 0.035, 0.0)]), 0.55)
    # quick incoming-deflect noise
    add(x, 0.0, burst_noise(int(0.06 * SR), 1800, 7000, 0.008, 0.0004), 0.5)
    x[-int(0.04 * SR):] *= np.linspace(1, 0, int(0.04 * SR))
    return norm(x, 0.85)


def alarm(secs=0.50):
    n = int(secs * SR); x = np.zeros(n)
    # urgent 2-tone ping: hi-lo-hi-lo
    for k, (t0, f) in enumerate([(0.0, 1318.5), (0.115, 880.0), (0.235, 1318.5), (0.350, 880.0)]):
        d = 0.105 if k < 3 else 0.10
        m = int(d * SR); t = tt(m)
        u = t / d
        ph = sweep(f * (1.0 + 0.012 * np.exp(-t / 0.02)))
        beep = (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.18 * np.sin(3 * ph) + 0.12 * np.sin(4 * ph))
        beep *= np.minimum(1, t / 0.004) * (0.55 + 0.45 * np.exp(-t / 0.05)) * np.clip((d - t) / 0.012, 0, 1)
        add(x, t0, beep, 0.8)
        # tiny attack click for urgency
        add(x, t0, burst_noise(int(0.02 * SR), 2000, 6000, 0.002, 0.0003), 0.25)
    x = hp(x, 250)
    return norm(np.tanh(1.3 * x / np.abs(x).max()), 0.60)      # level-matched to the other SFX (constant-tone so lower peak)


SFX = [("suitup", suitup), ("charge", charge), ("punchfire", punchfire), ("clank", clank), ("servo", servo),
       ("boost", boost), ("spark", spark), ("bonk", bonk), ("block", block), ("alarm", alarm)]


def write(x, path, max_peak=0.86, q=5):
    x = np.asarray(x, dtype=np.float64).copy()
    # de-click: 1.5 ms fade-in, 2 ms fade-out on every one-shot
    fi = int(0.0015 * SR); x[:fi] *= np.linspace(0, 1, fi)
    fo = int(0.002 * SR); x[-fo:] *= np.linspace(1, 0, fo)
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
    dec, _sr = sf.read(path, always_2d=True)
    print("%-22s %.3f s  peak %.3f  rms %.1f dB  first %.4f  last %.4f" % (
        os.path.basename(path), len(dec) / SR, float(np.abs(dec).max()), 20 * np.log10(np.sqrt(np.mean(dec ** 2)) + 1e-12),
        float(dec[0, 0]), float(dec[-1, 0])))


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].endswith(".py") and not sys.argv[1] in [n for n, _ in SFX] else OUT
    only = [a for a in sys.argv[1:] if a in [n for n, _ in SFX]]
    for nm, fn in SFX:
        if only and nm not in only:
            continue
        write(fn(), os.path.join(out, "sfx_%s.ogg" % nm))

"""Synthesised toilet one-shots for the boss fight's "Jeff shit his pants today" (Wren v37; realism pass v41, W278).

User: "With shitting sound effects". Written from scratch (no samples), so there is nothing to credit:
  sfx_fart.ogg   a long wet sputtering fart: a pulse train at a wobbling 60-120 Hz (the sphincter's flap rate)
                 through two body resonances, with bubbly noise on top and sputtering gaps toward the end
  sfx_plop.ogg   one turd landing in the pants: a bubble "bloop" (a sine falling 700 -> 180 Hz) over a low thump
  sfx_splat.ogg  a turd hitting the stage: a wet low-passed noise slap, a thump and a few crackles
  sfx_slap.ogg   a spank: a sharp skin crack, a flesh thwack and thump, the cheek's wobble

  sfx_cock, sfx_cannon, sfx_whoosh, sfx_snatch, sfx_thud   v49: Patrick's t-shirt cannon (see each function)

  python3 tools/boss_duet/make_sfx.py godot/hula/audio [names]   (needs numpy, scipy and ffmpeg)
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

def bubbles(n, k, lo=300, hi=900):
    """k wet bubble pops: short damped sines (5-15 ms) that glide down ~20% (Minnaert ring of a trapped air pocket)"""
    x = np.zeros(n)
    for _ in range(k):
        c0 = int(rng.uniform(0, 1) * (n - 0.02 * SR)); ln = int(rng.uniform(0.005, 0.015) * SR)
        tt = np.arange(ln) / SR; f = rng.uniform(lo, hi) * (1 - 0.2 * tt / tt[-1])
        x[c0:c0 + ln] += np.sin(np.cumsum(2 * np.pi * f / SR)) * np.exp(-tt / (ln / SR / 3)) * rng.uniform(0.3, 1)
    return x

def squelch(n, k, t0=0.0, t1=1.0):
    """wet squelch/crackle: 5-25 ms band-passed noise bursts (800-3000 Hz) at irregular times"""
    x = np.zeros(n)
    for _ in range(k):
        c0 = int(rng.uniform(t0, t1) * (n - 0.03 * SR)); ln = int(rng.uniform(0.005, 0.025) * SR)
        b = rng.standard_normal(ln) * np.hanning(ln) * rng.uniform(0.3, 1) * (1 + 0.5 * np.sin(np.arange(ln) / SR * 2 * np.pi * 90))
        x[c0:c0 + ln] += bp(b, rng.uniform(800, 3000), 2.0)
    return x

def fart(secs=1.35):
    """v41 (realism pass, W278): a real sphincter flap train. Each flap is its own glottal-like pulse whose period is
    jittered +-15%; the rate sags from ~150 to ~105 Hz with strain wobble, the tube resonance peaks ~250-300 Hz (the
    measured fart spectrum peak), a slower 15-35 Hz flutter opens and chokes it, wet bubble pops ride on top and it
    sputters out at the end"""
    n = int(SR * secs); x = np.zeros(n); t = np.arange(n) / SR
    pos = int(0.004 * SR); flap = 0
    while pos < n - 400:
        u = pos / n
        f0 = (150 - 45 * u) * (1 + 0.12 * np.sin(2 * np.pi * 2.3 * u * secs)) * rng.uniform(0.85, 1.15)
        per = int(SR / f0)
        ln = int(per * rng.uniform(0.35, 0.6))
        x[pos:pos + ln] += np.sin(np.linspace(0, np.pi, ln)) ** 3 * rng.uniform(0.6, 1.1)
        pos += per; flap += 1
    flut = 0.55 + 0.45 * np.sin(np.cumsum(2 * np.pi * (24 + 10 * smooth_noise(n, 2400)) / SR)) ** 2
    body = 1.0 * bp(x, 270, 2.2) + 0.6 * bp(x, 620, 3.0) + 0.2 * bp(x, 1400, 4) + 0.35 * lp(x, 180)
    body /= np.abs(body).max()
    breath = bp(rng.standard_normal(n), 2000, 0.8); breath /= np.abs(breath).max()
    wet = bubbles(n, 26); wet /= max(1e-9, np.abs(wet).max())
    env = np.minimum(1, t / 0.01) * np.minimum(1, (secs - t) / 0.3) * (1 + 0.6 * np.exp(-t / 0.06))
    gate = np.ones(n); s = 0.7                     # sputter: gaps, closer and longer toward the end
    while s < secs - 0.08:
        g0 = int(s * SR); gl = int(rng.uniform(0.02, 0.06) * SR); r = min(220, gl // 2)
        gate[g0:g0 + r] = np.linspace(1, 0, r); gate[g0 + r:g0 + gl] = 0; gate[g0 + gl:g0 + gl + r] = np.linspace(0, 1, r)[:len(gate[g0 + gl:g0 + gl + r])]
        s += rng.uniform(0.06, 0.13) * (1.4 - s / secs)
    xo = (body * flut + 0.06 * breath) * env * gate + 0.22 * wet * env
    return lp(xo, 3000, 4)

def plop(secs=0.4):
    """v41: a turd landing in his shorts: cloth muffles it (low-passed ~1.5 kHz, no water ring), a soft 40-60 ms thud,
    a wet squish and a couple of small bubble pops as it settles"""
    n = int(SR * secs); t = np.arange(n) / SR
    thud = np.sin(2 * np.pi * (85 + 50 * np.exp(-t / 0.015)) * t) * np.exp(-t / 0.05)
    squish = lp(rng.standard_normal(n), 900) * np.exp(-t / 0.045) * (1 + 0.6 * np.sin(2 * np.pi * 38 * t))
    tail = squelch(n, 5, 0.08, 0.6) * 0.5 + bubbles(n, 3, 250, 500) * 0.4
    return lp(1.0 * thud + 0.8 * squish / np.abs(squish).max() + tail, 1500, 3)

def splat(secs=0.6):
    """v41: a turd hitting the hard stage: a short 1-4 kHz contact click, a 120-200 Hz thump (30 ms), a low-passed wet
    slap, then the chunks and droplets landing as squelch crackles"""
    n = int(SR * secs); t = np.arange(n) / SR
    cl = int(0.006 * SR); click = np.zeros(n); click[:cl] = bp(rng.standard_normal(cl), 2200, 1.0) * np.hanning(cl)
    thump = np.sin(2 * np.pi * (150 + 60 * np.exp(-t / 0.01)) * t) * np.exp(-t / 0.03)
    slap = lp(rng.standard_normal(n), 1800, 4) * np.exp(-t / 0.04)
    crk = squelch(n, 10, 0.05, 0.55)
    return lp(0.6 * click / max(1e-9, np.abs(click).max()) + 1.0 * thump + 0.9 * slap / np.abs(slap).max() + 0.7 * crk / max(1e-9, np.abs(crk).max()), 3800, 2)

def slap(secs=0.42):
    """a flat hand spanking a bare-ish cheek (user: "so you really see him slapping better"): a 1-6 kHz crack with a
    sub-millisecond attack and ~7 ms decay (the palm and the skin meeting), a 200-450 Hz flesh thwack (~25 ms), a low
    100-160 Hz body thump, the cheek's quick wobble as a second, softer smack 45 ms later, and a short room tail"""
    n = int(SR * secs); t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    crack = hp(lp(noise, 6500, 2), 900, 2) * np.exp(-t / 0.007) * np.minimum(1, t / 0.0004)
    crack = 0.7 * crack + 0.5 * bp(crack, 2600, 1.4) + 0.3 * bp(crack, 4400, 2.0)
    thwack = bp(noise, 320, 1.2) * np.exp(-t / 0.025)
    thump = np.sin(2 * np.pi * (110 + 60 * np.exp(-t / 0.008)) * t) * np.exp(-t / 0.035)
    d = int(0.045 * SR); wob = np.zeros(n); wob[d:] = (hp(lp(noise, 3000), 600) * np.exp(-t / 0.006))[:n - d] * 0.35
    dry = (1.0 * crack / np.abs(crack).max() + 0.4 * thwack / np.abs(thwack).max() + 0.18 * thump + wob)
    tail = np.convolve(dry, lp(rng.standard_normal(int(0.09 * SR)), 4000) * np.exp(-np.arange(int(0.09 * SR)) / SR / 0.03))[:n]
    return dry + 0.035 * tail / max(1e-9, np.abs(tail).max()) * np.abs(dry).max()

# ---- v49: Patrick's t-shirt cannon (user: "It needs sound effects") ----
def cock(secs=0.7):
    """pulling the cannon out and charging it: two metallic clacks (a 6 ms crack ringing at 2.3 and 3.7 kHz, 25 ms)
    120 ms apart, then the CO2 valve opening: a hiss that swells 0.25 s and cuts as the chamber fills"""
    n = int(SR * secs); t = np.arange(n) / SR; x = np.zeros(n)
    for t0, g in [(0.0, 1.0), (0.12, 0.8)]:
        c0 = int(t0 * SR); tt = t[:n - c0]
        ring = (np.sin(2 * np.pi * 2300 * tt) + 0.6 * np.sin(2 * np.pi * 3700 * tt) + 0.3 * np.sin(2 * np.pi * 5200 * tt)) * np.exp(-tt / 0.025)
        crack = hp(rng.standard_normal(len(tt)), 1500) * np.exp(-tt / 0.004) * np.minimum(1.0, tt / 0.0005)   # 0.5 ms rise: no sample-0 pop
        x[c0:] += g * (0.5 * ring + 0.8 * crack)
    h0 = int(0.26 * SR); ht = t[:n - h0]
    env = np.minimum(1, ht / 0.25) * np.where(ht < 0.36, 1.0, np.exp(-(ht - 0.36) / 0.01))
    x[h0:] += 0.35 * hp(lp(rng.standard_normal(len(ht)), 9000), 2500) * env
    return x

def cannon(secs=0.9):
    """the shot: a pneumatic FWOOMP. A 55-90 Hz chest thump (90 ms), the air blast (band noise 300-2500 Hz with a 2 ms
    attack and 70 ms decay) with the tube's resonance at 180 Hz, a metal clank of the barrel, and the valve's hiss
    trailing 0.5 s"""
    n = int(SR * secs); t = np.arange(n) / SR
    thump = np.sin(2 * np.pi * (55 + 45 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.09)
    noise = rng.standard_normal(n)
    blast = hp(lp(noise, 2500, 2), 300, 2) * np.minimum(1, t / 0.002) * np.exp(-t / 0.07)
    blast = blast / np.abs(blast).max() + 0.6 * bp(blast, 180, 3.0) / max(1e-9, np.abs(bp(blast, 180, 3.0)).max())
    clank = (np.sin(2 * np.pi * 1450 * t) + 0.5 * np.sin(2 * np.pi * 2900 * t)) * np.exp(-t / 0.03)
    hiss = hp(lp(rng.standard_normal(n), 8000), 3000) * np.minimum(1, t / 0.05) * np.exp(-t / 0.22)
    return 1.0 * thump + 0.9 * blast + 0.12 * clank + 0.25 * hiss / np.abs(hiss).max()

def whoosh(secs=0.85):
    """the shirt tearing through the air: noise through a band that sweeps 1.8 kHz -> 600 Hz as it goes by (a Doppler
    drop), loud in the middle, with the cloth's flap (a 28 Hz flutter) on top"""
    n = int(SR * secs); t = np.arange(n) / SR; u = t / secs
    noise = rng.standard_normal(n); x = np.zeros(n); blk = 512
    for i in range(0, n, blk):
        f = 1800 * (600 / 1800) ** u[i]
        x[i:i + blk] = bp(noise[max(0, i - 2048):i + blk], f, 1.5)[-len(x[i:i + blk]):]
    env = np.sin(np.pi * np.clip(u * 1.1, 0, 1)) ** 1.5
    flap = 1 + 0.55 * np.sin(2 * np.pi * 28 * t + 2 * np.sin(2 * np.pi * 3 * t))
    return x * env * flap

def snatch(secs=0.5):
    """the hero snatches a shirt out of the air: a cloth snap (a 3 ms broadband crack, then a 40 ms low-passed whap of
    the fabric going taut) and a bright two-note chime (E6, B6) so a save reads as a win"""
    n = int(SR * secs); t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    snap = hp(noise, 1200) * np.exp(-t / 0.003) * np.minimum(1.0, t / 0.0005)   # 0.5 ms rise: the file used to start on a +0.40 step
    whap = lp(noise, 1600, 2) * np.exp(-t / 0.04) * (1 + 0.5 * np.sin(2 * np.pi * 60 * t))
    chime = np.zeros(n)
    for t0, f in [(0.03, 1318.5), (0.11, 1975.5)]:
        c0 = int(t0 * SR); tt = t[:n - c0]
        chime[c0:] += (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt / 0.12) * np.minimum(1, tt / 0.003)
    return 0.7 * snap / np.abs(snap).max() + 0.8 * whap / np.abs(whap).max() + 0.35 * chime

def thud(secs=0.7):
    """a shirt at cannon speed hitting a fan: a heavy body blow (a 45-110 Hz drop, 120 ms), a cloth-muffled smack, a
    crunch (bone and seat: 12 short crackles in the first 80 ms) and the seat creaking back"""
    n = int(SR * secs); t = np.arange(n) / SR
    body = np.sin(2 * np.pi * (45 + 65 * np.exp(-t / 0.025)) * t) * np.exp(-t / 0.12)
    smack = lp(rng.standard_normal(n), 1200, 3) * np.exp(-t / 0.035)
    crunch = squelch(n, 12, 0.0, 0.12)
    creak = np.zeros(n); c0 = int(0.18 * SR); tt = t[:n - c0]
    creak[c0:] = bp(np.sign(np.sin(2 * np.pi * (180 + 40 * np.sin(2 * np.pi * 4 * tt)) * tt)), 900, 4.0) * np.exp(-tt / 0.12) * np.minimum(1, tt / 0.03)
    return 1.0 * body + 0.8 * smack / np.abs(smack).max() + 0.6 * crunch / max(1e-9, np.abs(crunch).max()) + 0.12 * creak / max(1e-9, np.abs(creak).max())

def write(x, path, peak=0.84):          # 0.84 (-1.5 dBFS): room for Vorbis inter-sample overshoot (snatch was +0.45 dBFS true peak)
    x = hp(x, 35)
    x = x / np.abs(x).max() * peak
    head = int(0.003 * SR); x[:head] *= np.linspace(0, 1, head)   # de-click: snatch/cock start on a step
    tail = int(0.02 * SR); x[-tail:] *= np.linspace(1, 0, tail)
    with tempfile.TemporaryDirectory() as d:
        wv = os.path.join(d, "x.wav")
        with wave.open(wv, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((x * 32767).astype(np.int16).tobytes())
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wv, "-c:a", "libvorbis", "-q:a", "5", path], check=True)
    print("wrote", path, "%.2f s" % (len(x) / SR))

if __name__ == "__main__":
    # python3 make_sfx.py OUT [name ...]: every sound is made in order (the noise stays the same), only the named written
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    only = sys.argv[2:]
    for nm, fn in [("fart", fart), ("plop", plop), ("splat", splat), ("slap", slap),
                   ("cock", cock), ("cannon", cannon), ("whoosh", whoosh), ("snatch", snatch), ("thud", thud)]:
        x = fn()
        if not only or nm in only: write(x, os.path.join(out, "sfx_%s.ogg" % nm))

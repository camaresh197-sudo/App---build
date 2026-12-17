"""Crowd ambience for the anthem level's pronouncement ("Donald Trump!"): arena mural + cheering AND booing
(reaction swell right as the announcer introduces him, 4.05 s into announce.wav):
 - cheering: many "yeah/whoo" vowel voices (rising/falling f0, /a/-/e/ formants), band-limited crowd roar,
   dense clapping, a few finger whistles;
 - booing: many low "booo" voices (falling male f0 ~85-155 Hz, /u/ formants 320/760/2300 Hz) + low rumble.
Writes <temp>/opencode/anthem_voice/cheerboo.wav and encodes godot/hula/audio/anthem/cheerboo.ogg.
Run: python tools/trump_anthem/gen_crowd.py
"""
import os, subprocess, numpy as np, soundfile as sf

T = os.path.join(os.environ["TEMP"], "opencode", "anthem_voice")
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_OGG = os.path.join(REPO, "godot", "hula", "audio", "anthem", "cheerboo.ogg")
SR = 44100
DUR = 9.6
N = int(DUR * SR)
rng = np.random.default_rng(77123)
out = np.zeros((N, 2), dtype=np.float64)


def add(sig, t0, gl=1.0, gr=None):
    a = int(round(t0 * SR))
    if a >= N or a < 0: return
    gr = gl if gr is None else gr
    if sig.ndim == 1:
        n = min(len(sig), N - a)
        out[a:a + n, 0] += sig[:n] * gl
        out[a:a + n, 1] += sig[:n] * gr
    else:
        n = min(len(sig), N - a)
        out[a:a + n, :] += sig[:n, :]


def smoothstep(a, b, x):
    u = np.clip((x - a) / max(1e-6, b - a), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


tgrid = np.arange(N) / SR


def swell_env(t):
    """quiet murmur -> reaction swell on "Donald Trump!" (~4.1 s) -> hold -> fade before the song starts."""
    up = smoothstep(4.00, 4.62, t)
    down = 1.0 - smoothstep(8.55, 9.45, t)
    return (0.16 + 0.84 * up) * down


def vowel_voice(dur, f0a, f0b, formants, curve=1.0, vib=0.0, breath=0.0, src_pow=0.5, glide_pow=1.0):
    n = int(dur * SR); tt = np.arange(n) / SR
    u = tt / max(dur, 1e-6)
    f0 = f0a * (f0b / f0a) ** (u ** glide_pow)
    if vib > 0.0:
        f0 = f0 * (1.0 + vib * np.sin(2 * np.pi * (5.0 + 1.5 * rng.random()) * tt + rng.random() * 6.28))
    ph = 2 * np.pi * np.cumsum(f0) / SR
    s = np.zeros(n)
    fmax = 4200.0
    h = 1
    while h * f0b < fmax and h <= 60:
        fh = f0 * h
        amp = np.zeros(n)
        for F, BW, G in formants:
            amp += G * np.exp(-0.5 * ((fh - F) / BW) ** 2)
        if amp.max() > 0.012:
            s += (1.0 / (h ** src_pow)) * amp * np.sin(h * ph + rng.random() * 6.28)
        h += 1
    if breath > 0.0:
        nz = rng.standard_normal(n)
        # bright-ish breath band by differencing twice
        nz = np.diff(np.diff(nz, prepend=0.0), prepend=0.0)
        s += breath * nz
    # vowel mouth: quick attack, gentle release
    e = np.ones(n)
    na = min(n, int(0.045 * SR)); nr = min(n, int(min(0.20, dur * 0.35) * SR))
    e[:na] = np.linspace(0, 1, na) ** 1.3
    e[-nr:] *= np.linspace(1, 0, nr) ** 1.4
    return s * e


CHEER_F = [(820, 140, 1.0), (1280, 160, 0.66), (2720, 240, 0.34), (3650, 340, 0.16)]
BOO_F = [(330, 75, 1.0), (760, 120, 0.55), (2300, 230, 0.14)]
GIRL_F = [(950, 160, 1.0), (1500, 180, 0.55), (2900, 260, 0.30)]

# ---------------- cheering voices ("yeah!" / "whoo!")
cheer_specs = []
for i in range(34):   # the main eruption on "Donald Trump!"
    cheer_specs.append((rng.uniform(4.06, 6.9), rng.uniform(0.42, 1.0), 1.0))
for i in range(8):    # scattered cheers before the announcement lands
    cheer_specs.append((rng.uniform(0.4, 3.9), rng.uniform(0.3, 0.6), 0.42))
for i in range(8):    # late whoops
    cheer_specs.append((rng.uniform(6.9, 8.5), rng.uniform(0.32, 0.7), 0.8))
for t0, dur, gn in cheer_specs:
    female = rng.random() < 0.45
    if female:
        f0a = rng.uniform(270, 420); f0b = f0a * rng.uniform(1.15, 1.5)
        fm = GIRL_F if rng.random() < 0.5 else CHEER_F
    else:
        f0a = rng.uniform(170, 270); f0b = f0a * rng.uniform(1.12, 1.4)
        fm = CHEER_F
    # "yeah" rises quickly then sags a bit at the end; shape the pitch with a little arch
    v = vowel_voice(dur, f0a, f0b, fm, vib=0.012, breath=0.018, src_pow=0.55)
    nn = len(v); tt = np.arange(nn) / nn
    v *= (0.7 + 0.3 * np.sin(np.pi * np.clip(tt * 1.3, 0, 1)))
    pan = rng.uniform(-0.8, 0.8)
    gl = np.sqrt((1 - pan) * 0.5); gr = np.sqrt((1 + pan) * 0.5)
    add(v * 0.085 * gn, t0, gl, gr)

# ---------------- booing voices ("booo!")
boo_specs = []
for i in range(24):   # immediate jeers after "Donald Trump!"
    boo_specs.append((rng.uniform(4.08, 5.35), rng.uniform(0.75, 1.45), 1.0))
for i in range(10):   # renewed boos
    boo_specs.append((rng.uniform(5.6, 8.0), rng.uniform(0.8, 1.5), 90.0 if False else 0.85))
for i in range(5):    # a few beforehand
    boo_specs.append((rng.uniform(0.5, 3.8), rng.uniform(0.6, 1.1), 0.35))
for t0, dur, gn in boo_specs:
    f0a = rng.uniform(84, 158)
    f0b = f0a * rng.uniform(0.74, 0.88)   # "booo" drops in pitch
    v = vowel_voice(dur, f0a, f0b, BOO_F, vib=0.01, breath=0.004, src_pow=0.75, glide_pow=0.8)
    nn = len(v)
    # slow jaw/tongue wobble
    tt = np.arange(nn) / SR
    v *= 0.85 + 0.15 * np.sin(2 * np.pi * (1.6 + rng.random()) * tt + rng.random() * 6.28)
    pan = rng.uniform(-0.6, 0.6)
    gl = np.sqrt((1 - pan) * 0.5); gr = np.sqrt((1 + pan) * 0.5)
    add(v * 0.080 * gn, t0, gl, gr)

# ---------------- crowd noise bed: murmur + roar + boo rumble (decorrelated stereo, shaped in FFT)
env = swell_env(tgrid)


def band_noise(lo, hi, slope=0.0):
    """stereo band noise with soft edges, ~unit rms per channel."""
    w = rng.standard_normal((N, 2))
    Y = np.fft.rfft(w, axis=0); f = np.fft.rfftfreq(N, 1.0 / SR)
    lf = np.log2(np.maximum(f, 1.0))
    H = np.exp(-0.5 * ((lf - np.log2(np.sqrt(lo * hi))) / max(0.05, (np.log2(hi / lo) * 0.55))) ** 4)
    if slope:
        H = H * (np.maximum(f, 20.0) / 500.0) ** slope
    y = np.fft.irfft(Y * H[:, None], N, axis=0)
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-9)


def slow_am(rate_lo, rate_hi, depth):
    n_ctrl = int(DUR * 12) + 2
    c1 = rng.random(n_ctrl); c2 = rng.random(n_ctrl)
    tc = np.linspace(0, DUR, n_ctrl)
    a = np.interp(tgrid, tc, c1) * (1 - depth) + depth
    b = np.interp(tgrid, tc, c2) * (1 - depth) + depth
    return a, b


murmur = band_noise(160, 1100, -0.2) * 0.55
roar = band_noise(320, 3400, -0.05)
boo_rum = band_noise(120, 520, -0.35)
am1, am2 = slow_am(0.8, 3.5, 0.65)
base = (0.16 * 1.0)  # murmur under everything (pre-swell)
up = smoothstep(4.00, 4.62, tgrid)
down = 1.0 - smoothstep(8.55, 9.45, tgrid)
# murmur: present throughout, a little louder during the swell
for ch, am in ((0, am1), (1, am2)):
    out[:, ch] += murmur[:, ch] * (0.055 * (0.45 + 0.55 * up) * down * am)
    out[:, ch] += roar[:, ch] * (0.115 * up * down * (0.55 + 0.45 * am))
    out[:, ch] += boo_rum[:, ch] * (0.085 * up * down * (0.55 + 0.45 * am))

# ---------------- clapping (dense during the cheer)
nclap = 520
ct = []
while len(ct) < nclap:
    x = rng.uniform(3.9, 9.2)
    if rng.random() < float(swell_env(np.array([x]))[0]) ** 1.3:
        ct.append(x)
ct.sort()
klen = int(0.030 * SR); kt = np.arange(klen) / SR
for tc in ct:
    amp = rng.uniform(0.06, 0.16)
    nz = rng.standard_normal(klen)
    nz = np.diff(np.diff(nz, prepend=0.0), prepend=0.0)     # bright crack
    nz *= np.exp(-kt / rng.uniform(0.004, 0.010))
    pan = rng.uniform(-0.85, 0.85)
    add(nz * amp, tc, np.sqrt((1 - pan) * 0.5), np.sqrt((1 + pan) * 0.5))

# ---------------- a few finger whistles
for i in range(5):
    t0 = rng.uniform(4.5, 8.3); dur = rng.uniform(0.22, 0.45)
    nn = int(dur * SR); tt = np.arange(nn) / SR; u = tt / dur
    f = (1750 + 700 * np.sin(np.pi * u) + 40 * np.sin(2 * np.pi * 28 * tt)) * rng.uniform(0.9, 1.15)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) + 0.2 * np.sin(2 * ph)
    e = np.sin(np.pi * u) ** 1.2
    pan = rng.uniform(-0.7, 0.7)
    add(s * e * 0.035, t0, np.sqrt((1 - pan) * 0.5), np.sqrt((1 + pan) * 0.5))

# ---------------- master: fade in tiny, highpass 60 Hz (crowd not rumble below), normalise swell RMS
out[: int(0.03 * SR)] *= np.linspace(0, 1, int(0.03 * SR))[:, None]
Y = np.fft.rfft(out, axis=0); fr = np.fft.rfftfreq(N, 1.0 / SR)
H = 1.0 / (1.0 + (55.0 / np.maximum(fr, 1.0)) ** 4)
out = np.fft.irfft(Y * H[:, None], N, axis=0)
seg = out[int(4.7 * SR): int(8.5 * SR)]
r = float(np.sqrt(np.mean(seg ** 2))) + 1e-9
out *= 0.105 / r
pk = float(np.abs(out).max())
if pk > 0.55: out *= 0.55 / pk
out = np.tanh(out * 1.05) / np.tanh(1.05)
out[-int(0.08 * SR):] *= np.linspace(1, 0, int(0.08 * SR))[:, None]

os.makedirs(T, exist_ok=True)
wav = os.path.join(T, "cheerboo.wav")
sf.write(wav, out.astype(np.float32), SR, subtype="PCM_16")
print("cheerboo wav", round(len(out) / SR, 2), "s peak", round(float(np.abs(out).max()), 3),
      "swell rms", round(float(np.sqrt(np.mean(out[int(4.7 * SR): int(8.5 * SR)] ** 2))), 4),
      "base rms", round(float(np.sqrt(np.mean(out[int(0.3 * SR): int(3.6 * SR)] ** 2))), 4))
os.makedirs(os.path.dirname(OUT_OGG), exist_ok=True)
subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", wav, "-c:a", "libvorbis", "-q:a", "4", OUT_OGG], check=True)
print("wrote", OUT_OGG, os.path.getsize(OUT_OGG), "bytes")

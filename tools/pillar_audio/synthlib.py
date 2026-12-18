"""Tiny numpy synth toolkit for the Pillar of Jeff songs (168 BPM, E major, 80s mech anthem).
Pure numpy/scipy; no samples. Drums, band-limited saw/square oscillators, buses, effects."""
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve

SR = 44100
BPM = 134.4          # revision 2: 0.8 x 168
BEAT = 60.0 / BPM            # 0.357142857 s = 15750 samples
BAR = 4.0 * BEAT             # 1.428571 s   = 63000 samples
S16 = BEAT / 4.0             # 0.0892857 s  = 3937.5 samples
rng = np.random.default_rng(168)


def midi(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def secs(t):
    return int(round(t * SR))


def sos(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x, axis=-1)


def hp(x, f, order=2):
    return sos(x, "high", f, order)


def lp(x, f, order=2):
    return sos(x, "low", f, order)


def bp(x, lo, hi, order=2):
    return sos(x, "band", [lo, hi], order)


# ---------------- oscillators (band-limited additive, cached) ----------------
_cache = {}


def _cached(key, make):
    if key in _cache:
        return _cache[key]
    if len(_cache) > 900:
        _cache.clear()
    w = make()
    _cache[key] = w
    return w


def saw(freq, n, detune=0.0, max_h=32):
    """Band-limited sawtooth, length n samples, detune in cents."""
    key = ("s", round(freq, 3), n, round(detune, 2), max_h)

    def make():
        f = freq * 2.0 ** (detune / 1200.0)
        t = np.arange(n) / SR
        h = int(min(max_h, (SR * 0.45) // f))
        out = np.zeros(n)
        for k in range(1, h + 1):
            out += np.sin(2 * np.pi * k * f * t + 0.13 * k) / k
        return out * (2.0 / np.pi)
    return _cached(key, make)


def square(freq, n, detune=0.0, max_h=31):
    key = ("q", round(freq, 3), n, round(detune, 2), max_h)

    def make():
        f = freq * 2.0 ** (detune / 1200.0)
        t = np.arange(n) / SR
        h = int(min(max_h, (SR * 0.45) // f))
        out = np.zeros(n)
        for k in range(1, h + 1, 2):
            out += np.sin(2 * np.pi * k * f * t) / k
        return out * (4.0 / np.pi)
    return _cached(key, make)


def sine(freq, n, phase=0.0):
    return np.sin(2 * np.pi * freq * np.arange(n) / SR + phase)


def env_adsr(n, dur, a=0.004, d=0.12, s=0.65, r=0.05):
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / max(a, 1e-5))
    e *= s + (1.0 - s) * np.exp(-np.maximum(t - a, 0.0) / max(d, 1e-4))
    rel = np.clip((t - dur) / max(r, 1e-4), 0.0, 1.0)
    e *= (1.0 - rel) ** 1.6
    return e


def note(freq, dur, kind="saw", a=0.004, d=0.12, s=0.65, r=0.05, detune=0.0, max_h=32, vib=0.0, vib_hz=5.5):
    n = secs(dur + r) + 1
    if kind == "saw":
        w = saw(freq, n, detune, max_h).copy()
    elif kind == "sq":
        w = square(freq, n, detune, max_h).copy()
    else:
        w = sine(freq, n).copy()
    if vib:
        t = np.arange(n) / SR
        depth = 0.006 * vib * np.minimum(1.0, t / 0.12)
        w *= 1.0 + depth * np.sin(2 * np.pi * vib_hz * t)
    return w * env_adsr(n, dur, a, d, s, r)


def supersaw(freq, dur, a=0.008, d=0.2, s=0.7, r=0.08, detunes=(-11.0, 0.0, 11.0), max_h=24, vib=0.0):
    n = secs(dur + r) + 1
    e = env_adsr(n, dur, a, d, s, r)
    L = np.zeros(n); R = np.zeros(n)
    for i, dt in enumerate(detunes):
        w = saw(freq, n, dt, max_h)
        p = (i / (len(detunes) - 1) - 0.5) if len(detunes) > 1 else 0.0
        L += w * (1.0 - 0.55 * p); R += w * (1.0 + 0.55 * p)
    if vib:
        t = np.arange(n) / SR
        m = 1.0 + 0.007 * vib * np.minimum(1.0, t / 0.15) * np.sin(2 * np.pi * 5.4 * t)
        L *= m; R *= m
    g = 1.0 / max(1, len(detunes)) * 1.5
    return L * e * g, R * e * g


# ---------------- drums (mono, peak ~1) ----------------
def d_kick(punch=1.0, length=0.30):
    n = secs(length); t = np.arange(n) / SR
    f = 47.0 + 150.0 * np.exp(-t / 0.022) + 220.0 * np.exp(-t / 0.004)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.10)
    click = bp(rng.standard_normal(n), 1800, 5200) * np.exp(-t / 0.0035) * 0.55
    x = body + click
    x = np.tanh(1.9 * punch * x) / np.tanh(1.9)
    fi = secs(0.001); x[:fi] *= np.linspace(0, 1, fi)
    fo = secs(0.03); x[-fo:] *= np.linspace(1, 0, fo)
    return x / np.abs(x).max()


def d_snare(length=0.22, bright=1.0):
    n = secs(length); t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * (182.0 + 55.0 * np.exp(-t / 0.018)) * t) * np.exp(-t / 0.055)
    noise = rng.standard_normal(n)
    nz = bp(noise, 900, 7500) * np.exp(-t / 0.075)
    crack = bp(noise, 2500, 6000, 2) * np.exp(-t / 0.022)
    x = 0.55 * tone + 0.85 * nz + 0.45 * bright * crack
    x = np.tanh(1.5 * x / np.abs(x).max()) / np.tanh(1.5)
    fi = secs(0.0008); x[:fi] *= np.linspace(0, 1, fi)
    fo = secs(0.02); x[-fo:] *= np.linspace(1, 0, fo)
    return x / np.abs(x).max()


def gated_reverb_ir(gate=0.20, decay=0.055, bright=0.55):
    """80s gated reverb impulse: dense noise, fast-ish build, hard gate."""
    n = secs(gate); t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    nz = bp(nz, 350, 6500)
    env = (1.0 - np.exp(-t / 0.004)) * np.exp(-t / decay)
    env *= np.clip((gate - t) / 0.012, 0.0, 1.0)
    ir = nz * env
    return ir / np.sqrt(np.sum(ir ** 2))


def d_hat(open_=False, length=None, tone=0.0):
    length = length or (0.30 if open_ else 0.06)
    n = secs(length); t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    nz = hp(nz, 7000, 4)
    # metallic partials
    for f in (7800.0, 9100.0, 10600.0, 12300.0):
        nz += 0.10 * tone * np.sign(np.sin(2 * np.pi * f * t))
    decay = 0.10 if open_ else 0.016
    x = nz * np.exp(-t / decay)
    fi = secs(0.0005); x[:fi] *= np.linspace(0, 1, fi)
    fo = secs(0.01); x[-fo:] *= np.linspace(1, 0, fo)
    return x / np.abs(x).max()


def d_crash(length=1.8, bright=1.0):
    n = secs(length); t = np.arange(n) / SR
    nz = hp(rng.standard_normal(n), 3500, 2)
    metal = np.zeros(n)
    for f in (3710.0, 4430.0, 5210.0, 6080.0, 7250.0, 8530.0, 9800.0):
        metal += np.sign(np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)))
    metal = bp(metal, 3000, 9500)
    env = np.exp(-t / 0.42) * 0.65 + np.exp(-t / 0.09) * 0.5
    x = (0.8 * nz + 0.32 * bright * metal) * env
    fi = secs(0.0015); x[:fi] *= np.linspace(0, 1, fi)
    fo = secs(0.15); x[-fo:] *= np.linspace(1, 0, fo) ** 1.5
    return x / np.abs(x).max()


def d_tom(freq=110.0, length=0.30):
    n = secs(length); t = np.arange(n) / SR
    f = freq * (1.0 + 0.55 * np.exp(-t / 0.03))
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.11)
    skin = bp(rng.standard_normal(n), freq * 2.5, freq * 7.0) * np.exp(-t / 0.02) * 0.3
    x = np.tanh(1.4 * (body + skin)) / np.tanh(1.4)
    fi = secs(0.001); x[:fi] *= np.linspace(0, 1, fi)
    fo = secs(0.03); x[-fo:] *= np.linspace(1, 0, fo)
    return x / np.abs(x).max()


def riser(length, f0=300.0, f1=7000.0, tonal=0.35):
    """Noise + rising tone sweep, swell to the end (climax right at length)."""
    n = secs(length); t = np.arange(n) / SR; u = t / length
    nz = rng.standard_normal(n)
    # sweep a bandpass by crossfading 6 statically filtered bands
    fc = np.geomspace(f0, f1, 7)
    out = np.zeros(n)
    for i in range(6):
        w = np.clip(1.0 - np.abs(np.log(np.clip(fc[i] * (fc[i + 1] / fc[i]) ** np.clip(u * 6 - i, 0, 1), 1, 20000) / np.sqrt(fc[i] * fc[i + 1])) / np.log(fc[i + 1] / fc[i]) * 1.6, ), 0, 1)
        c = np.sqrt(fc[i] * fc[i + 1])
        out += bp(nz, c / 1.5, min(c * 1.5, 18000)) * w
    sweep = 2.0 ** (u * 3.0) * 180.0
    tone = np.sin(2 * np.pi * np.cumsum(sweep * 2.0) / SR) * 0.5 + np.sin(2 * np.pi * np.cumsum(sweep * 3.01) / SR) * 0.3
    env = u ** 1.8
    trem = 1.0 + 0.25 * np.sin(2 * np.pi * (4.0 + 14.0 * u) * t)
    x = (out / (np.abs(out).max() + 1e-9) + tonal * tone * trem) * env
    fo = secs(0.012); x[-fo:] *= np.linspace(1, 0, fo)
    return x / (np.abs(x).max() + 1e-9)


def reverse_cymbal(length=1.2):
    x = d_crash(length)
    x = x[::-1].copy()
    fi = secs(0.01); x[:fi] *= np.linspace(0, 1, fi)
    fo = secs(0.004); x[-fo:] *= np.linspace(1, 0, fo)
    return x


def kick_tick(freq=2400.0):
    """short 808-ish cowbell/click for offbeat accents"""
    n = secs(0.09); t = np.arange(n) / SR
    x = (np.sign(np.sin(2 * np.pi * 540 * t)) + np.sign(np.sin(2 * np.pi * 800 * t))) * np.exp(-t / 0.02)
    x = bp(x, 500, 4000)
    fo = secs(0.01); x[-fo:] *= np.linspace(1, 0, fo)
    return x / np.abs(x).max()


# ---------------- buses / mix helpers ----------------
class Song:
    """Multi-bus stereo timeline. add() places mono or stereo clips; wrap=True folds everything past N back to the start."""

    def __init__(self, n_samples, tail_s=3.0, wrap=False):
        self.N = n_samples
        self.wrap = wrap
        self.total = n_samples + (0 if wrap else secs(tail_s)) + secs(0.05)
        self.buses = {}

    def bus(self, name):
        if name not in self.buses:
            self.buses[name] = np.zeros((2, self.total + secs(2.5)))
        return self.buses[name]

    def add(self, bus, t, x, gain=1.0, pan=0.0):
        """t in seconds; x mono (n,) or stereo (2,n); pan -1..1 (mono only)."""
        b = self.bus(bus)
        s = secs(t)
        if s < 0:
            x = x[..., -s:]; s = 0
        n = x.shape[-1]
        if s + n > b.shape[1]:
            pad = s + n - b.shape[1]
            self.buses[bus] = np.concatenate([b, np.zeros((2, pad))], axis=1)
            b = self.buses[bus]
        if x.ndim == 1:
            a = (pan + 1.0) * np.pi / 4.0
            b[0, s:s + n] += x * gain * np.cos(a)
            b[1, s:s + n] += x * gain * np.sin(a)
        else:
            b[:, s:s + n] += x * gain

    def _fold_raw(self, b):
        """wrap mode: periodic fold of a raw bus onto N samples."""
        out = np.zeros((2, self.N))
        for off in range(0, b.shape[1], self.N):
            c = b[:, off:off + self.N]
            out[:, :c.shape[1]] += c
        return out

    def mixdown(self):
        """Apply per-bus processing and return the stereo mix: (2,N) in wrap mode, else (2,total)."""
        N = self.N
        L = N if self.wrap else self.total
        mix = np.zeros((2, L))

        def get(name):
            raw = self.buses.get(name)
            if raw is None:
                return None
            return self._fold_raw(raw) if self.wrap else raw[:, :L]

        def circ(fn, x, pad=8192):
            if not self.wrap:
                return fn(x)
            p = min(pad, L)
            y = np.concatenate([x[:, -p:], x, x[:, :p]], axis=1)
            y = fn(y)
            return y[:, p:p + L]

        def conv(x, ir):
            y = fftconvolve(x, ir, mode="full", axes=1)
            if not self.wrap:
                return y[:, :L]
            out = y[:, :L].copy()
            tail = y[:, L:]
            for off in range(0, tail.shape[1], L):
                c = tail[:, off:off + L]
                out[:, :c.shape[1]] += c
            return out

        self.bus_stats = {}

        def put(x, gain=1.0, name=""):
            if x is not None:
                n = min(L, x.shape[1])
                y = x[:, :n] * gain
                mix[:, :n] += y
                seg = y if not self.wrap else y[:, :N]
                self.bus_stats[name] = (float(np.abs(seg).max()), float(np.sqrt(np.mean(seg ** 2))), float(np.percentile(np.abs(seg), 99.9)))

        put(get("kick"), 0.56, "kick")
        # snare = dry + gated reverb
        sn = get("snare")
        if sn is not None:
            ir = gated_reverb_ir()
            wetL = conv(sn[0:1], ir[None, :])[0]
            wetR = conv(sn[1:2] * 0.92 + sn[0:1] * 0.08, ir[None, :])[0]
            wet = np.stack([wetL, wetR])
            put(sn + 0.26 * wet, 0.46, "snare")
        put(get("hats"), 0.62, "hats")
        put(get("toms"), 0.44, "toms")
        cr = get("crash")
        if cr is not None:
            put(circ(lambda z: hp(z, 2500, 2), cr), 0.46, "crash")
        bs = get("bass")
        if bs is not None:
            bs = circ(lambda z: np.tanh(1.3 * lp(hp(z, 38, 2), 1400, 2)), bs)
            put(bs, 0.34, "bass")
        gt = get("gtr")
        if gt is not None:
            gpk = np.abs(gt).max() + 1e-9

            def _gtr_fx(z):
                z = hp(z, 120, 2)
                z = lp(z, 6500, 2) + 0.45 * hp(lp(z, 6500, 2), 2200, 1)
                return np.tanh(1.6 * z / gpk) * 0.8 * gpk
            gt = circ(_gtr_fx, gt)
            put(gt, 0.54, "gtr")
        ar = get("arp")
        if ar is not None:
            ar = circ(lambda z: hp(z, 320, 2), ar)
            d = int(round(BEAT * 0.75 * SR)); fb = 0.34
            wetL = np.zeros_like(ar); wetR = np.zeros_like(ar)
            for k in range(1, 4):
                sh = (d * k) % L if self.wrap else d * k
                if sh >= L:
                    break
                g = fb ** k
                if k % 2 == 1:
                    wetR[:, sh:] += ar[:, :L - sh] * g
                    if self.wrap and sh > 0:
                        wetR[:, :sh] += ar[:, L - sh:] * g
                else:
                    wetL[:, sh:] += ar[:, :L - sh] * g
                    if self.wrap and sh > 0:
                        wetL[:, :sh] += ar[:, L - sh:] * g
            put(ar + wetL * 0.6 + wetR * 0.6, 0.21, "arp")
        pd = get("pad")
        if pd is not None:
            put(circ(lambda z: lp(hp(z, 150, 2), 5000, 2), pd), 0.17, "pad")
        br = get("brass")
        if br is not None:
            put(circ(lambda z: lp(hp(z, 140, 2), 6000, 2), br), 0.15, "brass")
        ld = get("lead")
        if ld is not None:
            lpk = np.abs(ld).max() + 1e-9
            ld = circ(lambda z: hp(z, 250, 2), ld)
            put(np.tanh(1.2 * ld / lpk) * lpk, 0.20, "lead")
        put(get("fx"), 0.42, "fx")
        put(get("drone"), 0.80, "drone")
        put(get("vocals"), 1.0, "vocals")
        raw = self.buses.get("vocals")
        self.vox_raw = (self._fold_raw(raw) if self.wrap else raw[:, :L]).copy() if raw is not None else np.zeros((2, L))
        return mix


def soft_limit(x, ceiling, knee_frac=0.55):
    """Soft-knee peak limiter: transparent below the knee, tanh shoulder up to ceiling (never exceeds it)."""
    knee = ceiling * knee_frac
    a = np.abs(x)
    out = x.copy()
    over = a > knee
    if np.any(over):
        out[over] = np.sign(x[over]) * (knee + (ceiling - knee) * np.tanh((a[over] - knee) / (ceiling - knee)))
    return out


def master(x, target_rms_db=-15.0, peak_ceiling=0.88, rms_slice=None, low_shelf_db=0.0, knee_frac=0.55,
           hshelf_db=7.0, mud_cut=0.18):
    """High-pass, mud cut, high shelf, RMS normalise through a soft limiter; ceiling guaranteed."""
    x = np.array(x, dtype=np.float64)
    x = hp(x, 28, 2)
    if mud_cut:
        x = x - mud_cut * bp(x, 150, 380, 1)
    if hshelf_db:
        x = x + (10 ** (hshelf_db / 20) - 1) * hp(x, 3200, 1)
    if low_shelf_db:
        x = x + (10 ** (low_shelf_db / 20) - 1) * lp(x, 100, 2)
    sl = slice(rms_slice[0], rms_slice[1]) if rms_slice else slice(None)

    def rms_of(y):
        return float(np.sqrt(np.mean(y[:, sl] ** 2)))

    target = 10 ** (target_rms_db / 20)
    g = target / (rms_of(x) + 1e-12)
    y = x
    for _ in range(6):
        y = soft_limit(x * g, peak_ceiling, knee_frac)
        r = rms_of(y)
        if r >= target * 0.995:
            break
        g *= min(1.35, target / (r + 1e-12))
    # final trim so the RMS lands on target without breaking the ceiling
    y = y * min(1.0, target / (rms_of(y) + 1e-12))
    y = np.clip(y, -peak_ceiling, peak_ceiling)
    return y

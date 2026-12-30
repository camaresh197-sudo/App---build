"""The sound tools the fight and Jake share: noise, swishes, rooms, throats, bubbles and the CC0 recordings in rec/."""
import os
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve
SR = 44100; R = np.random.default_rng(4)
def T(d): return np.arange(int(SR * d)) / SR
def noise(d): return R.standard_normal(int(SR * d))
def filt(x, lo=None, hi=None, o=2):
    if lo: x = sosfilt(butter(o, lo, "highpass", fs=SR, output="sos"), x)
    if hi: x = sosfilt(butter(o, min(hi, SR * .45), "lowpass", fs=SR, output="sos"), x)
    return x
def sweep(f0, f1, d, k=1.0):      # sine whose pitch slides
    u = (T(d) / d) ** k; return np.sin(2 * np.pi * np.cumsum(f0 * (f1 / f0) ** u) / SR)
def env(d, a=.002, dec=.1): t = T(d); return np.minimum(t / a, 1) * np.exp(-np.maximum(t - a, 0) / dec)
def hump(d, p=.45, w=2.0): u = T(d) / d; return np.where(u < p, u / p, (1 - u) / (1 - p)) ** w
def movingband(d, f0, f1, q=.5):      # noise through a band that slides: a swish
    n = noise(d); out = np.zeros_like(n); B = 14; e = np.linspace(0, len(n), B + 1).astype(int); w = 900
    for i in range(B):
        f = f0 * (f1 / f0) ** ((i + .5) / B); s = filt(n, f * (1 - q * .6), f * (1 + q)); m = np.zeros_like(n); m[e[i]:e[i + 1]] = 1; m = np.convolve(m, np.hanning(w) / np.hanning(w).sum(), "same"); out += s * m
    return out
def mix(*a):
    n = max(int(o * SR) + len(x) for x, o in a); y = np.zeros(n)
    for x, o in a: i = int(o * SR); y[i:i + len(x)] += x
    return y
def drive(x, k): return np.tanh(x * k) / np.tanh(k)
def room(x, d=.25, w=.16, hi=5000): h = noise(d) * np.exp(-T(d) / (d * .28)); h = filt(h, 200, hi); h /= np.sqrt((h ** 2).sum()); y = w * fftconvolve(x, h); y[:len(x)] += x; return y
def chip(f, d, duty=.5): p = (np.cumsum(np.broadcast_to(f, int(SR * d))) / SR) % 1; return np.where(p < duty, 1.0, -1.0)
def bell(f, d, dec): t = T(d); return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (dec * q)) for r, a, q in [(1, 1, 1), (2.01, .5, .6), (2.98, .35, .4), (5.1, .2, .22), (7.3, .12, .12)])
REC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rec")
def rec(n, k=1.0, d=None):      # a recording, k = speed and pitch, d = cut to this many seconds
    x = sf.read(f"{REC}/{n}.flac")[0]
    if k != 1.0: x = np.interp(np.arange(0, len(x) - 1, k), np.arange(len(x)), x)
    if d and len(x) > d * SR: x = x[:int(d * SR)].copy(); f = int(len(x) * .35); x[-f:] *= np.linspace(1, 0, f) ** 1.5
    return x
def throat(f0, d, shape):      # a rough buzzing throat through an open mouth
    t = T(d); f = np.interp(t / d, [0, .3, 1], [f0 * .8, f0, f0 * .7]) * (1 + .06 * filt(noise(d), None, 30) / .03 * .02) * (1 + .10 * np.sin(2 * np.pi * 27 * t)); s = 2 * ((np.cumsum(f) / SR) % 1) - 1
    s = s * (1 + .5 * np.sign(np.sin(np.pi * np.cumsum(f) / SR))) + noise(d) * .12
    return sum(filt(s, c * .8, c * 1.25) * g for c, g in shape)
def bubbles(d, n, lo=180, hi=900):
    y = np.zeros(int(SR * d) + SR // 4)
    for _ in range(n): f = R.uniform(lo, hi); b = sweep(f, f * R.uniform(1.4, 2.4), .035) * env(.035, .004, .012); i = R.integers(0, int(SR * d)); y[i:i + len(b)] += b * R.uniform(.3, 1)
    return y[:int(SR * d)]

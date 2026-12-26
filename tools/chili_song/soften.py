"""Takes the edge off a harsh take: narrow peaks between 1.8 and 10 kHz are pulled down to their surroundings, then the upper mids and top are lowered. soften(x, 1) gentle, 2 strong"""
import numpy as np
from scipy.signal import stft, istft
from scipy.ndimage import median_filter
def soften(x, amt, sr=44100):
    f, _, Z = stft(x, sr, nperseg=2048, noverlap=1792); db = 20 * np.log10(np.abs(Z) + 1e-9)
    over = np.maximum(0, db - median_filter(db, size=(41, 1)) - 4) * np.clip((f - 1400) / 600, 0, 1)[:, None] * np.clip((11000 - f) / 1000, 0, 1)[:, None]
    lf = np.log2(np.maximum(f, 20)); tilt = -3.5 * amt * np.exp(-((lf - np.log2(3600)) / .55) ** 2) - 3.0 * amt / (1 + (5500 / np.maximum(f, 1)) ** 6)
    y = istft(Z * 10 ** ((tilt[:, None] - np.minimum(over * .4 * amt, 9)) / 20), sr, nperseg=2048, noverlap=1792)[1]
    y = y[:len(x)]; env = lambda z: np.sqrt(np.convolve(z ** 2, np.ones(4410) / 4410, "same")) + 1e-9
    g = env(x[:len(y)]) / env(y); g /= np.median(g[env(y) > env(y).max() * .15])      # a held note is all narrow peaks: keep the loudness he sang it at
    return y * np.clip(g, .5, 3.5)

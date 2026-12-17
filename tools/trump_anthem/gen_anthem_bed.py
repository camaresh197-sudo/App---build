"""Full Star-Spangled Banner instrumental bed for the anthem level (plays under Trump's singing, 78.74 s).
Follows the exact note pitches & timings of the sung take (tools' full_target.json melody), in G major:
music-box/flute lead + warm string pad chords + soft upright bass + a light 3/4 march snare/bass-drum.
The ear shot at 17.44 s stops the band; it resumes with a cymbal swell on "Whose broad stripes" at 22.06 s.
Writes <temp>/opencode/anthem_voice/anthem_bed.wav (44.1 kHz stereo float) and encodes godot/hula/audio/anthem/anthem_bed.ogg.
Run: python tools/trump_anthem/gen_anthem_bed.py
"""
import os, subprocess, numpy as np, soundfile as sf

T = os.path.join(os.environ["TEMP"], "opencode", "anthem_voice")
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_OGG = os.path.join(REPO, "godot", "hula", "audio", "anthem", "anthem_bed.ogg")
SR = 44100
DUR = 78.74
rng = np.random.default_rng(20261217)

# (index, start_ms, end_ms, [midi pitches], [note durations s]) -- the sung melody's own target
SEGS = [
    ("L1_1", 150, 4436, [50, 47, 43, 47, 50, 55, 55], [0.5357, 0.1786, 0.7143, 0.7143, 0.7143, 0.7143, 0.7142]),
    ("L1_2", 4436, 8721, [59, 57, 55, 47, 49, 50], [0.5357, 0.1786, 0.7143, 0.7143, 0.7143, 1.4285]),
    ("L2_1", 8841, 13127, [50, 50, 59, 57, 55, 54], [0.3571, 0.3571, 1.0714, 0.3571, 0.7143, 1.4287]),
    ("L2_2", 13127, 17413, [52, 54, 55, 55, 50, 47, 43], [0.3571, 0.3571, 0.7143, 0.7143, 0.7143, 0.7143, 0.7143]),
    ("L3_1", 22063, 26349, [50, 47, 43, 47, 50, 55], [0.5357, 0.1786, 0.7143, 0.7143, 0.7143, 1.4285]),
    ("L3_2", 26349, 30634, [59, 57, 55, 47, 49, 50], [0.5357, 0.1786, 0.7143, 0.7143, 0.7143, 1.4285]),
    ("L4_1", 30754, 35040, [50, 50, 59, 57, 55, 54], [0.3571, 0.3571, 1.0714, 0.3571, 0.7143, 1.4287]),
    ("L4_2", 35040, 39326, [52, 54, 55, 55, 50, 47, 43], [0.3571, 0.3571, 0.7143, 0.7143, 0.7143, 0.7143, 0.7143]),
    ("L5_1", 39446, 43731, [59, 59, 59, 60, 62, 62], [0.3571, 0.3571, 0.7143, 0.7143, 0.7143, 1.4286]),
    ("L5_2", 43731, 48017, [60, 59, 57, 59, 60, 60], [0.3571, 0.3571, 0.7143, 0.7143, 0.7143, 1.4286]),
    ("L6_1", 48137, 52423, [60, 60, 59, 57, 55, 54, 54], [0.3571, 0.3571, 1.0714, 0.3571, 0.7143, 0.7143, 0.7144]),
    ("L6_2", 52423, 56709, [52, 54, 55, 47, 49, 50], [0.3571, 0.3571, 0.7143, 0.7143, 0.7143, 1.4286]),
    ("L7_1", 56829, 61329, [50, 50, 55, 55, 55, 54, 52, 52], [0.375, 0.375, 0.75, 0.75, 0.375, 0.375, 0.75, 0.75]),
    ("L7_2", 61329, 66579, [52, 57, 60, 59, 57, 55, 55, 54], [0.75, 0.75, 0.375, 0.375, 0.375, 0.375, 0.75, 1.5]),
    ("L8_1", 66699, 69879, [50, 50, 55, 57, 59, 60], [0.3975, 0.3975, 1.1925, 0.3975, 0.3975, 0.3975]),
    ("L8_2", 69879, 74649, [62, 55, 57, 59, 60, 57], [1.59, 0.3975, 0.3975, 1.1925, 0.3975, 0.795]),
    ("L8_3", 74649, 77239, [55], [2.59]),
]

# chord changes inside each segment: (offset s, chord)
SCHED = {
    "L1_1": [(0.0, "G")],
    "L1_2": [(0.0, "G"), (2.1429, "A7"), (2.8572, "D")],
    "L2_1": [(0.0, "G"), (2.1429, "D")],
    "L2_2": [(0.0, "G"), (2.1429, "D"), (2.8572, "G")],
    "L3_1": [(0.0, "G")],
    "L3_2": [(0.0, "G"), (2.1429, "A7"), (2.8572, "D")],
    "L4_1": [(0.0, "G"), (2.1429, "D")],
    "L4_2": [(0.0, "G"), (2.1429, "D"), (2.8572, "G")],
    "L5_1": [(0.0, "G"), (1.4286, "C"), (2.8572, "D")],
    "L5_2": [(0.0, "Am"), (1.4286, "G"), (2.8572, "C")],
    "L6_1": [(0.0, "C"), (2.1429, "D")],
    "L6_2": [(0.0, "Em"), (2.1429, "A7"), (2.8572, "D")],
    "L7_1": [(0.0, "G"), (3.0, "D"), (3.75, "G")],
    "L7_2": [(0.0, "C"), (1.5, "G"), (2.625, "G"), (3.75, "D7")],
    "L8_1": [(0.0, "G"), (1.9875, "D7"), (2.7825, "G")],
    "L8_2": [(0.0, "G"), (2.385, "C"), (3.5775, "D7")],
    "L8_3": [(0.0, "G")],
}
CHORDS = {
    "G": [43, 50, 55, 59, 62], "C": [48, 55, 60, 64], "D": [50, 57, 62, 66], "Em": [52, 59, 64, 67],
    "Am": [45, 52, 57, 60], "D7": [50, 57, 60, 66], "A7": [45, 52, 55, 61],
}
# march pulse per segment: (beat length s, beats)
BEATS = {
    "L7_1": (0.75, 6), "L7_2": (0.75, 7),
    "L8_1": (0.795, 4), "L8_2": (0.795, 6), "L8_3": (0.795, 3),
}
GAP_A, GAP_B = 17.43, 22.05     # ear gunshot -> band stops; resumes on L3


def hz(m): return 440.0 * 2.0 ** ((m - 69) / 12.0)


N = int(DUR * SR) + SR
out = np.zeros((N, 2), dtype=np.float64)


def add(sig, t0, gl=1.0, gr=None, mono=True):
    """sig: 1-D (placed both sides or panned) or 2-D (N,2)."""
    a = int(round(t0 * SR))
    if a >= N or a < 0: return
    if sig.ndim == 1:
        gr = gl if gr is None else gr
        n = min(len(sig), N - a)
        out[a:a + n, 0] += sig[:n] * gl
        out[a:a + n, 1] += sig[:n] * gr
    else:
        n = min(len(sig), N - a)
        out[a:a + n, :] += sig[:n, :]


def env_ar(n, att, rel, curve=1.5):
    e = np.ones(n)
    na = min(n, max(1, int(att * SR))); nr = min(n, max(1, int(rel * SR)))
    e[:na] *= np.linspace(0.0, 1.0, na) ** curve
    e[-nr:] *= np.linspace(1.0, 0.0, nr) ** curve
    return e


def lead_note(m, d, vel=1.0):
    f = hz(m)
    length = d + 0.26
    n = int(length * SR); tt = np.arange(n) / SR
    vib = 1.0 + 0.0026 * np.sin(2 * np.pi * 5.1 * tt + m * 0.7) * np.clip(tt / 0.22, 0.0, 1.0)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    s = (np.sin(ph) + 0.30 * np.sin(2 * ph) * np.exp(-tt / 0.34) + 0.13 * np.sin(3 * ph) * np.exp(-tt / 0.20)
         + 0.05 * np.sin(4 * ph) * np.exp(-tt / 0.12))
    e = env_ar(n, 0.022, 0.20, 1.4)
    e *= 0.70 + 0.30 * np.exp(-tt / max(0.30, d * 1.7))
    s = s * e * 0.34 * vel
    # octave-up celesta sparkle, decays quickly
    ph2 = 2 * np.pi * 2.0 * np.cumsum(f * vib) / SR
    cel = np.sin(ph2) * np.exp(-tt / 0.16) * env_ar(n, 0.012, 0.10, 1.3) * 0.085 * vel
    # stereo double (slightly delayed/flipped) for width
    wl = s * 0.72 + cel * 0.55
    wr = s * 0.72 + cel * 0.75
    dl = int(0.010 * SR); dr = int(0.016 * SR)
    L = np.zeros(n + dl); R = np.zeros(n + dr)
    L[dl:] = wl; R[dr:] = wr
    return np.stack([L[:n], R[:n]], axis=1)


def pad_chord(notes, dur, vel=1.0):
    length = dur + 0.42
    n = int(length * SR); tt = np.arange(n) / SR
    L = np.zeros(n); R = np.zeros(n)
    for j, m in enumerate(notes):
        f = hz(m)
        for side, det in ((0, 1.0 + 0.0016), (1, 1.0 - 0.0016)):
            p = 2 * np.pi * f * det * tt
            s = 0.55 * np.sin(p) + 0.20 * np.sin(2 * p) + 0.09 * np.sin(3 * p) + 0.04 * np.sin(4 * p)
            s *= 0.78 + 0.22 * np.sin(2 * np.pi * (0.21 + 0.05 * j) * tt + j * 1.3 + side)
            g = 0.52 if j == 0 else 0.36
            if side == 0: L += s * g
            else: R += s * g
    e = env_ar(n, 0.30, 0.42, 1.4)
    e *= 0.82 + 0.18 * np.exp(-tt / max(0.6, dur * 1.2))
    k = 0.115 * vel * e
    return np.stack([L * k, R * k], axis=1)


def bass_note(m, d=0.9, vel=1.0):
    f = hz(m)
    n = int((d + 0.25) * SR); tt = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * tt) + 0.32 * np.sin(2 * np.pi * 2 * f * tt) * np.exp(-tt / 0.35) + 0.10 * np.sin(2 * np.pi * 3 * f * tt) * np.exp(-tt / 0.18)
    e = np.exp(-tt / max(0.25, d * 0.85)) * env_ar(n, 0.012, 0.16, 1.3)
    return s * e * 0.20 * vel


def snare(vel=1.0):
    n = int(0.16 * SR); tt = np.arange(n) / SR
    noise = rng.standard_normal(n)
    # crude band shaping: differentiate + smooth
    b = np.convolve(noise, [0.18, -0.1, -0.12, 0.08, 0.06], mode="same")
    b = b - np.convolve(b, np.ones(48) / 48.0, mode="same") * 0.0
    body = np.sin(2 * np.pi * (185.0 + 20.0 * rng.random()) * tt) * np.exp(-tt / 0.045)
    s = (b * 0.55 + body * 0.45) * np.exp(-tt / 0.065)
    s[: int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))
    return s * 0.085 * vel


def bass_drum(vel=1.0):
    n = int(0.30 * SR); tt = np.arange(n) / SR
    f = 112.0 * np.exp(-tt / 0.11) + 46.0
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-tt / 0.13)
    s[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
    return s * 0.18 * vel


def cymbal_swell(dur, vel=1.0):
    n = int(dur * SR); tt = np.arange(n) / SR
    x = np.linspace(0.0, 1.0, n)
    noise = rng.standard_normal(n)
    # keep it high & bright
    hp = np.diff(noise, prepend=0.0)
    hp = hp - np.convolve(hp, np.ones(16) / 16.0, mode="same")
    env = (x ** 2.3) * 0.075 * vel
    return hp * env


def crash(vel=1.0):
    n = int(1.4 * SR); tt = np.arange(n) / SR
    noise = rng.standard_normal(n)
    hp = np.diff(np.diff(noise, prepend=0.0), prepend=0.0)
    s = hp * np.exp(-tt / 0.38) * 0.06 * vel
    s[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    return s


# ---------------- melody lead
for si, (idx, t0ms, t1ms, pitches, durs) in enumerate(SEGS):
    t = t0ms / 1000.0
    for k, (m, d) in enumerate(zip(pitches, durs)):
        vel = 1.0
        if k == 0: vel = 1.12                 # phrase/segment downbeat
        if d >= 1.2: vel = max(vel, 1.08)       # long notes sing out
        if idx == "L8_3": vel = 1.06
        add(lead_note(m, d, vel), t, 1.0)
        t += d

# ---------------- strings pad + bass + march percussion
for idx, t0ms, t1ms, pitches, durs in SEGS:
    t0 = t0ms / 1000.0; t1 = t1ms / 1000.0; slen = t1 - t0
    ch_sched = SCHED[idx]
    for ci, (off, chn) in enumerate(ch_sched):
        nxt = ch_sched[ci + 1][0] if ci + 1 < len(ch_sched) else slen
        cd = nxt - off
        notes = CHORDS[chn]
        add(pad_chord(notes, cd, 1.0 if off == 0.0 else 0.92), t0 + off, 1.0)
        add(bass_note(notes[0], min(cd, 1.1), 1.05 if off == 0.0 else 0.8), t0 + off, 1.0)
    beat, nb = BEATS.get(idx, (0.7142857, 6))
    for b in range(nb):
        bt = t0 + b * beat
        if bt > t1 - 0.03: break
        if b % 3 == 0:
            add(bass_drum(1.0 if b == 0 else 0.75), bt, 1.0)
        else:
            add(snare(rng.uniform(0.78, 1.0)), bt, 1.0)
            # soft ghost 16th after the beat gives it a march skip
            if b % 3 == 2:
                add(snare(0.35), bt + beat * 0.5, 1.0)
    # little snare pickup into the next phrase (not into the gunshot gap)
    if idx not in ("L2_2", "L8_3"):
        for i in range(4):
            add(snare(0.30 + 0.12 * i), t1 - 0.36 + i * 0.09, 1.0)

# cymbal swell into the resume after the interlude, into L7 and the final phrase
add(cymbal_swell(0.55, 1.0), GAP_B - 0.55)
add(crash(0.9), GAP_B, 1.0)
add(cymbal_swell(0.5, 0.8), 56.829 - 0.5)
add(cymbal_swell(0.6, 0.85), 74.649 - 0.6)
add(crash(1.0), 74.649, 1.0)
# timpani-ish low hit under "brave"
add(bass_drum(1.1), 74.649, 1.0)

out = out[:int(DUR * SR)]
# ---------------- ear-shot band cut: silence from the gunshot until the resume swell
a = int(GAP_A * SR); b = int((GAP_B - 0.60) * SR)
fade = int(0.015 * SR)
out[a:a + fade] *= np.linspace(1.0, 0.0, fade)[:, None]
out[a + fade:b] = 0.0

# master: highpass 32 Hz, gentle soft clip, peak 0.62, fade in/out
Y = np.fft.rfft(out, axis=0); fr = np.fft.rfftfreq(len(out), 1.0 / SR)
H = 1.0 / (1.0 + (32.0 / np.maximum(fr, 1.0)) ** 4)
out = np.fft.irfft(Y * H[:, None], len(out), axis=0)
fi = int(0.04 * SR); out[:fi] *= np.linspace(0, 1, fi)[:, None] ** 1.5
fo = int(1.1 * SR); out[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.5
out = np.tanh(out * 1.15) / np.tanh(1.15)
out = out / (np.abs(out).max() + 1e-9) * 0.50

os.makedirs(T, exist_ok=True)
wav = os.path.join(T, "anthem_bed.wav")
sf.write(wav, out.astype(np.float32), SR, subtype="PCM_16")
rms = float(np.sqrt(np.mean(out ** 2)))
print("anthem_bed wav", round(len(out) / SR, 2), "s peak", round(float(np.abs(out).max()), 3), "rms", round(rms, 4))
os.makedirs(os.path.dirname(OUT_OGG), exist_ok=True)
subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", wav, "-c:a", "libvorbis", "-q:a", "4", OUT_OGG], check=True)
print("wrote", OUT_OGG, os.path.getsize(OUT_OGG), "bytes")

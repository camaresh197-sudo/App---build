"""Quiet instrumental prelude bed for the anthem level's timer + announcer intro: the opening two phrases of
The Star-Spangled Banner (public domain melody, John Stafford Smith 1778; C major, 3/4) on a soft music-box/flute
lead over warm string-pad chords, fading in/out under the PA voice. Writes <temp>/opencode/anthem_voice/prelude.wav."""
import os, numpy as np, soundfile as sf

T = os.path.join(os.environ["TEMP"], "opencode", "anthem_voice")
SR = 24000
DUR = 14.4
FREQ = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}

def hz(name):
    n = name[:-1]; o = int(name[-1])
    midi = 12 * (o + 1) + FREQ[n]
    return 440.0 * 2.0 ** ((midi - 69) / 12.0)

# (note, seconds) -- two opening phrases ("O say can you see ..." / "What so proudly we hailed ...")
MEL = [
    ("G4", .45), ("E4", .30), ("C4", .48), ("E4", .36), ("G4", .48), ("C5", .85), ("E5", .55), ("D5", .40),
    ("C5", .40), ("E4", .34), ("F#4", .40), ("G4", 1.05),
    ("G4", .42), ("G4", .32), ("E5", .55), ("D5", .40), ("C5", .40), ("B4", .40), ("A4", .42), ("B4", .40),
    ("C5", .55), ("C5", .42), ("G4", .50), ("E4", .38), ("C4", 1.00),
]
CHORD_OF = {"G4": "C", "E4": "C", "C4": "C", "C5": "C", "E5": "C", "D5": "G", "F#4": "D", "B4": "G", "A4": "F", "F5": "F", "G5": "C"}
CHORDS = {
    "C": ["C3", "G3", "E4", "G4"], "G": ["G2", "D3", "B3", "G4"], "D": ["D3", "A3", "F#4", "A4"],
    "F": ["F2", "C3", "A3", "F4"], "Am": ["A2", "E3", "C4", "E4"],
}
out = np.zeros(int(DUR * SR) + SR, dtype=np.float64)

def add(sig, t0, gain=1.0):
    a = int(t0 * SR)
    if a >= len(out): return
    b = min(len(out), a + len(sig))
    out[a:b] += sig[: b - a] * gain

def note_env(n, attack, release, dur):
    env = np.ones(n)
    na = max(1, int(attack * SR)); nr = max(1, int(release * SR))
    na = min(na, n); nr = min(nr, n)
    env[:na] = np.linspace(0.0, 1.0, na) ** 1.5
    env[-nr:] *= np.linspace(1.0, 0.0, nr) ** 1.5
    return env

# soft lead (flute/music box): few harmonics, gentle decay, a little vibrato
t_cur = 0.0
times = []
for nm, d in MEL:
    times.append((t_cur, d, nm))
    t_cur += d
# extend the last note's ring
last_t, last_d, last_nm = times[-1]
t_cur = min(DUR - 0.05, last_t + max(last_d, 1.35))

for t0, d, nm in times:
    f = hz(nm)
    dur = d + 0.22
    n = int(dur * SR)
    tt = np.arange(n) / SR
    vib = 1.0 + 0.0022 * np.sin(2 * np.pi * 5.2 * tt) * np.clip(tt / 0.25, 0, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    sig = np.sin(ph) + 0.30 * np.sin(2 * ph) * np.exp(-tt / 0.28) + 0.08 * np.sin(3 * ph) * np.exp(-tt / 0.18)
    env = note_env(n, 0.035, min(0.22, d * 0.45 + 0.06), d)
    env *= 0.62 + 0.38 * np.exp(-tt / max(0.35, d * 1.6))
    add(sig * env, t0, 0.36)

# warm pad chords: each chord follows the melody's harmony in blocks (change when the chord changes)
sections = []
for t0, d, nm in times:
    ch = CHORD_OF.get(nm, "C")
    if not sections or sections[-1][2] != ch:
        if sections:
            sections[-1][1] = t0 - sections[-1][0]
        sections.append([t0, 0.0, ch])
    sections[-1][1] = (t0 + d) - sections[-1][0]
# merge very short passing chords into neighbours
merged = []
for sec in sections:
    if sec[1] < 0.6 and merged:
        merged[-1][1] += sec[1]
    else:
        merged.append(list(sec))
if len(merged) > 1 and merged[-1][0] + merged[-1][1] < DUR:
    merged[-1][1] = DUR - merged[-1][0]
for idx, (t0, d, ch) in enumerate(merged):
    dur = min(d + 0.55, DUR - t0 + 0.25)
    if dur <= 0.1: continue
    n = int(dur * SR); tt = np.arange(n) / SR
    sig = np.zeros(n)
    for j, nm in enumerate(CHORDS[ch]):
        f = hz(nm)
        det = 1.0 + (0.0015 if j % 2 else -0.0015)
        p = 2 * np.pi * f * det * tt
        # soft string patch: odd/even partials rolled off, slow chorus beating
        s = 0.55 * np.sin(p) + 0.22 * np.sin(2 * p) + 0.10 * np.sin(3 * p) + 0.05 * np.sin(4 * p)
        s *= 0.75 + 0.25 * np.sin(2 * np.pi * (0.23 + 0.07 * j) * tt + j)
        sig += s * (0.55 if j == 0 else 0.38)
    env = note_env(n, 0.42, 0.55, d)
    add(sig * env, t0, 0.20)
# low C bass drone under the hall (very quiet)
n = int(DUR * SR); tt = np.arange(n) / SR
drone = (np.sin(2 * np.pi * hz("C2") * tt) * 0.6 + np.sin(2 * np.pi * hz("G2") * tt) * 0.25)
drone *= note_env(n, 1.2, 2.0, DUR)
out[:n] += drone * 0.045

out = out[: int(DUR * SR)].copy()
# global fades + gentle soft clip, peak -12 dBFS
fi = int(0.30 * SR); out[:fi] *= np.linspace(0, 1, fi) ** 1.4
fo = int(2.1 * SR); out[-fo:] *= np.linspace(1, 0, fo) ** 1.5
out = np.tanh(out * 1.1) / np.tanh(1.1)
out = out / (np.abs(out).max() + 1e-9) * 0.27
os.makedirs(T, exist_ok=True)
sf.write(os.path.join(T, "prelude.wav"), out.astype(np.float32), SR, subtype="PCM_16")
print("prelude", round(len(out) / SR, 2), "s peak", round(float(np.abs(out).max()), 3), "rms", round(float(np.sqrt(np.mean(out ** 2))), 4))

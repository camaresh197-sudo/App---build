"""Build the two Pillar of Jeff songs (numpy synth, no samples):

  godot/hula/audio/pillar/pillar_intro.ogg        50.0 s stereo, 168 BPM, E major: 4.0 s intro + 32 bars + final crash at 49.714 s
  godot/hula/audio/pillar/pillar_fight_loop.ogg  16 bars = 22.857142857 s = 1,008,000 samples, seamless (wrapped rendering)

Vocals come from:
  WORK/suit_song/*.wav        SUIT robot lines + GO! shouts (build_vox_piper.py)
  SOULX_DIR/intro_s5_a.wav, intro_s5_b.wav   Jeff's sung lines (soulx_run.py)
Writes WORK/intro_captions.json (exact caption times) and prints mix stats.

Usage: python build_songs.py [--work DIR] [--soulx DIR] [--only intro|loop] [--allow-missing-soulx]
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np, soundfile as sf, librosa

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from synthlib import *

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "godot", "hula", "audio", "pillar")
TMP = os.path.join(os.environ.get("TEMP", "."), "opencode")

T0 = 4.0
LOOP_BARS = 16
LOOP_N = LOOP_BARS * 63000          # 1,008,000 samples exactly
INTRO_N = 50 * SR                   # 2,205,000 samples

CH = {
    "E":   dict(bass=40, pow=(40, 47, 52), triad=(52, 56, 59), high=(64, 68, 71, 76)),
    "B":   dict(bass=35, pow=(47, 54, 59), triad=(59, 63, 66), high=(66, 71, 75, 78)),
    "C#m": dict(bass=37, pow=(49, 56, 61), triad=(61, 64, 68), high=(68, 73, 76, 80)),
    "A":   dict(bass=33, pow=(45, 52, 57), triad=(57, 61, 64), high=(64, 69, 73, 76)),
    "D":   dict(bass=38, pow=(50, 57, 62), triad=(62, 66, 69), high=(69, 74, 78, 81)),
}

# ------------------------------------------------------------------ instruments
def gtr_hit(S, t, dur, chord, accent=1.0, decay=0.08, sus=0.45, rel=0.03, gain=1.0):
    notes = CH[chord]["pow"]
    n = secs(dur + rel) + 1
    e = env_adsr(n, dur, 0.003, decay, sus, rel)
    L = np.zeros(n); R = np.zeros(n)
    for m in notes:
        f = midi(m)
        for dt in (-9.0, 2.0):
            L += saw(f, n, dt, 26)
        for dt in (-2.0, 9.0):
            R += saw(f, n, dt, 26)
    g = accent * gain / (len(notes) * 2.0)
    S.add("gtr", t, np.stack([L * e * g, R * e * g]))


def gtr_bar(S, t_bar, chord, pat, gain=1.0, chug_dur=0.075, ring=0.36):
    for i, c in enumerate(pat):
        if c == ".":
            continue
        t = t_bar + i * S16
        if c == "R":
            gtr_hit(S, t, ring, chord, accent=0.95, decay=0.30, sus=0.42, rel=0.05, gain=gain)
        elif c == "H":
            gtr_hit(S, t, 0.20, chord, accent=0.85, decay=0.16, sus=0.50, rel=0.04, gain=gain)
        else:
            acc = 1.0 if c == "X" else 0.70
            gtr_hit(S, t, chug_dur, chord, accent=acc, decay=0.04, sus=0.30, rel=0.025, gain=gain)


BASS_PAT = {
    "drive": [(0, 0), (2, 0), (4, 12), (6, 0), (8, 0), (10, 12), (12, 0), (14, 7)],
    "8ths":  [(0, 0), (2, 0), (4, 0), (6, 12), (8, 0), (10, 0), (12, 0), (14, 12)],
    "jeff":  [(0, 0), (2, 0), (4, 0), (6, 0), (8, 12), (10, 0), (12, 0), (14, 7)],
    "hook":  [(0, 0), (2, 0), (4, 0), (6, 12), (8, 0), (10, 0), (12, 12), (14, 7)],
    "16ths": [(i, 0 if i % 4 != 2 else 12) for i in range(16)],
    "16root": [(i, 0) for i in range(16)],
}


def bass_note(m, dur, gain=1.0):
    n = secs(dur + 0.03) + 1
    e = env_adsr(n, dur, 0.003, 0.09, 0.62, 0.025)
    w = 0.55 * saw(midi(m), n, 0, 18) + 0.28 * square(midi(m + 12), n, 3.0, 9) + 0.80 * sine(midi(m), n)
    return w * e * gain


def bass_bar(S, t_bar, chord, pat="drive", gain=1.0):
    root = CH[chord]["bass"]
    short = pat == "16ths" or pat == "16root"
    for step, off in BASS_PAT[pat]:
        if short:
            S.add("bass", t_bar + step * S16, bass_note(root + off, S16 * 0.85, gain * (1.0 if step % 4 == 0 else 0.85)), pan=0.0)
        else:
            g = gain * (1.0 if step % 4 == 0 else 0.86)
            S.add("bass", t_bar + step * S16, bass_note(root + off, 0.150 if off == 0 else 0.115, g), pan=0.0)


ARP_SEQ = [0, 1, 2, 3, 2, 1, 2, 3, 0, 1, 2, 3, 2, 3, 2, 1]
ARP_SEQ_B = [0, 2, 1, 3, 2, 1, 3, 2, 0, 2, 1, 3, 2, 3, 1, 2]


def arp_note(m, dur=0.085, gain=1.0):
    n = secs(dur + 0.05) + 1
    e = env_adsr(n, dur, 0.002, 0.045, 0.18, 0.045)
    w = 0.75 * square(midi(m), n, 0, 9) + 0.5 * saw(midi(m), n, 4.0, 14)
    return w * e * gain


def arp_bar(S, t_bar, chord, gain=1.0, octave=0, seq=ARP_SEQ, ramp=0.0):
    hi = CH[chord]["high"]
    for i, idx in enumerate(seq):
        m = hi[idx] + 12 * octave
        g = gain * (1.0 if i % 4 == 0 else 0.78) * (1.0 + ramp * i / 15.0)
        pan = -0.32 if i % 2 == 0 else 0.32
        S.add("arp", t_bar + i * S16, arp_note(m, gain=g), pan=pan)


def pad_chord(S, t, chord, dur, gain=1.0, extra_octave=False, a=0.10, d=0.5, s=0.8, r=0.22, notes=None):
    notes = list(notes or CH[chord]["triad"])
    if extra_octave:
        notes = notes + [notes[0] + 12]
    n = secs(dur + r) + 1
    L = np.zeros(n); R = np.zeros(n)
    for m in notes:
        fl, fr = supersaw(midi(m), dur, a=a, d=d, s=s, r=r, detunes=(-9.0, 0.0, 9.0), max_h=16, vib=0.8)
        k = min(n, len(fl))
        L[:k] += fl[:k]; R[:k] += fr[:k]
    g = gain / len(notes) * 1.5
    S.add("pad", t, np.stack([L * g, R * g]))


def brass_stab(S, t, chord, dur=0.16, gain=1.0, octave=1):
    notes = CH[chord]["triad"]
    n = secs(dur + 0.07) + 1
    L = np.zeros(n); R = np.zeros(n)
    for m in notes:
        fl, fr = supersaw(midi(m + 12 * octave), dur, a=0.012, d=0.09, s=0.45, r=0.07, detunes=(-8.0, 0.0, 8.0), max_h=20, vib=0.0)
        k = min(n, len(fl))
        L[:k] += fl[:k]; R[:k] += fr[:k]
    g = gain / len(notes) * 1.6
    S.add("brass", t, np.stack([L * g, R * g]))


# ------------------------------------------------------------------ drums
KIT = None


def kit():
    global KIT
    if KIT is None:
        KIT = dict(kick=d_kick(), kick_soft=d_kick(0.85, 0.26), snare=d_snare(), snare_ghost=d_snare(0.14, 0.6),
                   hat=d_hat(False), ohat=d_hat(True), crash=d_crash(1.9), crash_long=d_crash(2.8),
                   tom_h=d_tom(170), tom_m=d_tom(130), tom_l=d_tom(98), rev=reverse_cymbal(1.25), clank=kick_tick())
    return KIT


DRUM_KINDS = {
    # kind: kick steps, snare steps, hat steps (16ths), open hat steps, hat gain
    "verse":  ([0, 6, 8], [4, 12], [0, 2, 4, 6, 8, 10, 12, 14], [14], 0.62),
    "build":  ([0, 4, 8, 12], [4, 12], list(range(16)), [], 0.42),
    "chorus": ([0, 6, 8, 10], [4, 12], list(range(16)), [14], 0.44),
    "jeff":   ([0, 6, 8, 14], [4, 12], [0, 2, 4, 6, 8, 10, 12, 14], [10], 0.62),
    "hook":   ([0, 4, 8, 12], [4, 12], list(range(16)), [14], 0.46),
    "s7":     ([0, 4, 8, 12], [4, 12], list(range(16)), [6, 14], 0.50),
    "final":  ([0, 4, 8, 12], [4, 12], list(range(16)), [14], 0.48),
}


def drum_bar(S, t_bar, kind, energy=1.0, crash=True, crash_side=1, snare=True, except_=(), ghost=False):
    K = kit()
    ks, ss, hs, os_, hg = DRUM_KINDS[kind]
    if "kick" not in except_:
        for s in ks:
            S.add("kick", t_bar + s * S16, K["kick"], gain=0.95 * energy * (1.0 if s % 4 == 0 else 0.84))
    if snare and "snare" not in except_:
        for s in ss:
            S.add("snare", t_bar + s * S16, K["snare"], gain=0.95 * energy)
        if ghost:
            for s in (7, 15):
                S.add("snare", t_bar + s * S16, K["snare_ghost"], gain=0.30 * energy)
    if "hats" not in except_:
        for s in hs:
            if s in os_:
                continue
            g = hg * energy * (1.0 if s % 4 == 0 else (0.72 if s % 2 == 0 else 0.5))
            S.add("hats", t_bar + s * S16, K["hat"], gain=g, pan=0.22)
        for s in os_:
            S.add("hats", t_bar + s * S16, K["ohat"], gain=hg * 1.25 * energy, pan=0.22)
    if crash:
        S.add("crash", t_bar, K["crash"], gain=0.9 * energy, pan=0.22 * crash_side)


def tom_fill(S, t_start, beats=1.0, gain=1.0, hits=6):
    K = kit()
    names = ["tom_h", "tom_h", "tom_m", "tom_m", "tom_l", "tom_l"]
    pans = {"tom_h": -0.3, "tom_m": 0.0, "tom_l": 0.3}
    dt = beats * BEAT / hits
    for k in range(hits):
        nm = names[k % len(names)] if hits == 6 else names[min(5, k * 6 // hits)]
        S.add("toms", t_start + k * dt, K[nm], gain=gain * (0.75 + 0.25 * k / max(1, hits - 1)), pan=pans[nm])


def snare_roll(S, t_start, dur, g0=0.25, g1=0.9, div=4):
    K = kit()
    n = int(round(dur / (BEAT / div)))
    for k in range(n):
        g = g0 + (g1 - g0) * (k / max(1, n - 1)) ** 1.3
        S.add("snare", t_start + k * BEAT / div, K["snare"], gain=g)


def whistle_up(S, t, dur, f0=420.0, f1=1250.0, gain=0.5):
    """pitch-rise synth lead / siren for builds (adds to brass bus)"""
    n = secs(dur); u = np.arange(n) / n
    f = f0 * (f1 / f0) ** u
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)) * (0.25 + 0.75 * u ** 1.5) * (1 + 0.12 * np.sin(2 * np.pi * 18 * np.arange(n) / SR))
    fo = secs(0.02); x[-fo:] *= np.linspace(1, 0, fo)
    L = x * np.clip(u * 2, 0, 1) * gain * 0.5
    R = x * np.clip((1 - u) * 2 + 0.2, 0, 1) * gain * 0.5
    S.add("brass", t, np.stack([L, R]))


# ------------------------------------------------------------------ vocal helpers
def load_mono(path, sr=SR):
    y, s = sf.read(path)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if s != sr:
        y = librosa.resample(y.astype(np.float32), orig_sr=s, target_sr=sr)
    return y.astype(np.float64)


def level_vox(y, rms_db=-16.0, peak=0.86):
    rms = np.sqrt(np.mean(y[np.abs(y) > 1e-4] ** 2))
    y = y * (10 ** (rms_db / 20) / (rms + 1e-9))
    pk = np.abs(y).max()
    if pk > peak:
        y = y * (peak / pk)
    return y


class Vox:
    def __init__(self, work, soulx):
        self.work = work; self.soulx = soulx; self.cache = {}

    def suit(self, name):
        if name not in self.cache:
            self.cache[name] = load_mono(os.path.join(self.work, "suit_song", name + ".wav"))
        return self.cache[name]

    def go(self, S, t, gain=1.0, layers=3):
        for k in range(layers):
            y = self.suit("go_%d" % k)
            off = (0.0, 0.006, 0.013)[k]
            pan = (-0.3, 0.0, 0.3)[k] * (0.7 + 0.3 * gain)
            S.add("vocals", t + off, y, gain=0.98 * gain, pan=pan)


# ------------------------------------------------------------------ INTRO
SEC_CH = {
    1: ["E", "E", "E", "E"],
    2: ["E", "B", "C#m", "A"],
    3: ["A", "B", "C#m", "B"],
    4: ["E", "B", "C#m", "A"],
    5: ["C#m", "A", "E", "B"],
    6: ["E", "B", "C#m", "A"],
    7: ["E", "E", "D", "E"],
    8: ["E", "B", "C#m", "B"],
}
SEC_BAR = {1: 0, 2: 4, 3: 8, 4: 12, 5: 16, 6: 20, 7: 24, 8: 28}


def build_intro(work, soulx, allow_missing=False):
    N = INTRO_N
    S = Song(N, tail_s=1.0)
    V = Vox(work, soulx)

    def tb(bar, beat=0.0):
        return T0 + (bar * 4.0 + beat) * BEAT

    # ================= 0.0 - 4.0 : wind, drone swell, distant bell, riser =================
    n = secs(4.3); t = np.arange(n) / SR
    wenv = np.clip(t / 1.0, 0, 1) * np.clip((4.0 - t) / 1.3, 0, 1) ** 1.4
    for ch, pan in ((0, -0.6), (1, 0.6)):
        nz = bp(rng.standard_normal(n), 260, 1300, 2) + 0.5 * lp(rng.standard_normal(n), 280, 2)
        wob = 0.62 + 0.38 * np.sin(2 * np.pi * 0.33 * t + ch * 1.9) * np.sin(2 * np.pi * 0.19 * t + 0.5 + ch)
        S.add("fx", 0.0, nz * wenv * wob, gain=0.36, pan=pan)
    # low drone swell on E
    n = secs(4.15); t = np.arange(n) / SR
    denv = np.clip(t / 2.3, 0, 1) ** 1.6 * np.clip((4.0 - t) / 0.5, 0, 1)
    dr = (0.55 * sine(midi(28), n) + 0.50 * 0.5 * (saw(midi(40), n, -5, 14) + saw(midi(40), n, 5, 14))
          + 0.34 * saw(midi(47), n, 0, 12) + 0.22 * 0.5 * (saw(midi(52), n, 6, 12) + saw(midi(52), n, -6, 12)))
    dr = lp(dr * denv * (1.0 + 0.07 * np.sin(2 * np.pi * 0.8 * t)), 900, 2)
    S.add("drone", 0.0, np.stack([dr, np.roll(dr, 260)]), gain=0.62)

    # distant bell (FM), with a quiet echo
    def bell(freq, dur=1.7, index=2.2):
        nb = secs(dur); t = np.arange(nb) / SR
        mod = index * np.exp(-t / 0.22) * np.sin(2 * np.pi * freq * 3.01 * t)
        x = np.sin(2 * np.pi * freq * t + mod) * np.exp(-t / 0.42)
        x += 0.35 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t / 0.22)
        return x * np.minimum(1.0, t / 0.004)
    for tt, f, pan, g in [(1.15, midi(76), -0.4, 0.30), (1.15 + 0.286, midi(83), -0.2, 0.14),
                          (2.35, midi(71), 0.4, 0.26), (2.35 + 0.286, midi(76), 0.2, 0.12)]:
        S.add("fx", tt, bell(f), gain=g, pan=pan)
    # Jeff's a cappella line over the quiet bed (SoulX, same voice as S5): "Gayness is the best trait of all!"
    p0 = os.path.join(soulx, "intro_jeff_0.wav")
    if os.path.exists(p0):
        y0 = load_mono(p0)
        y0 = level_vox(y0, rms_db=-14.5, peak=0.86)
        t_j0 = 1.95
        S.add("vocals", t_j0, y0, gain=1.28)
        # touch of reverb: short stereo noise IR, mixed in the vocals bus
        n_ir = secs(0.85); ti = np.arange(n_ir) / SR
        irL = lp(hp(rng.standard_normal(n_ir) * np.exp(-ti / 0.26) * np.clip(ti / 0.012, 0, 1), 320, 2), 5200, 2)
        irR = lp(hp(rng.standard_normal(n_ir) * np.exp(-ti / 0.26) * np.clip(ti / 0.012, 0, 1), 320, 2), 5200, 2)
        irL /= np.sqrt(np.sum(irL ** 2)); irR /= np.sqrt(np.sum(irR ** 2))
        wl = np.convolve(y0, irL)[:len(y0) + n_ir]; wr = np.convolve(y0, irR)[:len(y0) + n_ir]
        S.add("vocals", t_j0, np.stack([wl, wr]) * 0.24 * 1.28)
        print("  jeff intro_jeff_0 placed at", round(t_j0, 3), "dur", round(len(y0) / SR, 3))
    elif allow_missing:
        print("  WARNING missing", p0)
    else:
        raise FileNotFoundError(p0)
    # riser + reverse cymbal + crash on the drop (4.0), kept clear of Jeff's line
    S.add("fx", 3.10, riser(0.90, 450, 8000, 0.3), gain=0.85, pan=0.0)
    S.add("crash", 4.0 - 0.75, reverse_cymbal(0.75), gain=0.50, pan=-0.1)
    S.add("crash", T0, kit()["crash_long"], gain=1.0, pan=0.0)

    # ================= S1 bars 0-3 : GO! GO! GO! stop-time =================
    go_steps = [[0, 4, 8], [0, 4, 8], [0, 4, 8], [0, 4, 8, 10]]
    K = kit()
    for i in range(4):
        t_bar = tb(i); ch = "E"
        for j, st in enumerate(go_steps[i]):
            tt = t_bar + st * S16
            acc = 1.0 if st % 4 == 0 else 0.9
            S.add("kick", tt, K["kick"], gain=0.95)
            S.add("snare", tt, K["snare"], gain=0.82)
            gtr_hit(S, tt, 0.105, ch, accent=acc, decay=0.07, sus=0.35, rel=0.03, gain=1.05)
            brass_stab(S, tt, ch, dur=0.12, gain=1.0, octave=1)
            S.add("bass", tt, bass_note(CH[ch]["bass"], 0.12, 1.0))
            V.go(S, tt - 0.004, gain=[1.25, 1.32, 1.4, 1.5][i])
        # rising energy: hats, arps per bar
        if i >= 1:
            for s in range(0, 16, 2):
                S.add("hats", t_bar + s * S16, K["hat"], gain=0.5, pan=0.22)
        if i >= 2:
            for s in range(0, 16, 2):
                S.add("hats", t_bar + s * S16 + S16, K["hat"], gain=0.34, pan=0.22)
            arp_bar(S, t_bar, ch, gain=0.72, octave=0)
        if i == 3:
            arp_bar(S, t_bar, ch, gain=0.25, octave=1)
            # extra stop-time hits before the fill, then tom fill into S2
            S.add("kick", t_bar + 12 * S16, K["kick"], gain=0.85)
            tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.85, hits=6)
            pad_chord(S, t_bar, ch, BEAT * 0.9, gain=0.9, extra_octave=True)
        # soft pad under bars 1-2
        if i in (1, 2):
            pad_chord(S, t_bar, ch, BEAT * 2.2, gain=0.55 + 0.12 * i, extra_octave=False)

    # ================= S2 bars 4-7 : verse drive (E B C#m A) =================
    for i, ch in enumerate(SEC_CH[2]):
        bar = 4 + i; t_bar = tb(bar)
        drum_bar(S, t_bar, "verse", energy=0.95, crash=(i in (0, 2)), crash_side=1 if i == 0 else -1, ghost=True)
        gtr_bar(S, t_bar, ch, "X.x.X.x.X.x.X.x.", gain=0.92, chug_dur=0.095, ring=0.3)
        gtr_hit(S, t_bar, 0.32, ch, accent=0.9, decay=0.25, sus=0.45, rel=0.04, gain=0.78)
        bass_bar(S, t_bar, ch, "8ths")
        arp_bar(S, t_bar, ch, gain=0.74, octave=0)
        pad_chord(S, t_bar, ch, BAR * 0.96, gain=0.82, extra_octave=False)
        brass_stab(S, t_bar, ch, dur=0.15, gain=0.75, octave=1)
        brass_stab(S, t_bar + 6 * S16, ch, dur=0.10, gain=0.55, octave=1)
        if i == 3:
            tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.8, hits=6)
            snare_roll(S, t_bar + 12 * S16, BEAT * 0.5, 0.35, 0.7, 4)
    V.go(S, tb(4) - 1e-6, 0.95, layers=2)   # a single distant GO on the downbeat

    # ================= S3 bars 8-11 : pre-chorus build (A B C#m B) =================
    for i, ch in enumerate(SEC_CH[3]):
        bar = 8 + i; t_bar = tb(bar)
        e = 0.92 + 0.03 * i
        drum_bar(S, t_bar, "build", energy=e, crash=(i in (0, 2)), crash_side=-1 if i == 0 else 1)
        gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=0.90 + 0.03 * i, chug_dur=0.082)
        bass_bar(S, t_bar, ch, "drive")
        arp_bar(S, t_bar, ch, gain=0.82 + 0.04 * i, octave=0)
        pad_chord(S, t_bar, ch, BAR * 0.98, gain=0.95 + 0.05 * i, extra_octave=True)
        for st, g in ((0, 0.85), (6, 0.65), (10, 0.6), (14, 0.7)):
            brass_stab(S, t_bar + st * S16, ch, dur=0.13, gain=g * (0.9 + 0.08 * i), octave=1)
        if i == 3:
            snare_roll(S, t_bar + 8 * S16, BEAT * 2.0, 0.30, 0.95, 4)
            snare_roll(S, t_bar + 14 * S16, BEAT * 0.5, 0.5, 0.9, 8)
            whistle_up(S, t_bar + 8 * S16, BEAT * 2.0, 420, 1300, gain=0.55)

    # ================= S4 bars 12-15 : chorus 1 (E B C#m A) =================
    for i, ch in enumerate(SEC_CH[4]):
        bar = 12 + i; t_bar = tb(bar)
        drum_bar(S, t_bar, "chorus", energy=1.0, crash=(i in (0, 1, 2)), crash_side=1 if i % 2 == 0 else -1, ghost=False)
        gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=1.0, chug_dur=0.082)
        bass_bar(S, t_bar, ch, "drive")
        arp_bar(S, t_bar, ch, gain=0.92, octave=0)
        pad_chord(S, t_bar, ch, BAR * 0.98, gain=1.1, extra_octave=True)
        for st, g in ((0, 0.95), (6, 0.72), (12, 0.78)):
            brass_stab(S, t_bar + st * S16, ch, dur=0.15, gain=g, octave=1)
            if g > 0.8:
                brass_stab(S, t_bar + st * S16, ch, dur=0.15, gain=0.5, octave=2)
        if i == 3:
            tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.85, hits=6)

    # ================= S5 bars 16-19 : Jeff's feature (C#m A E B) =================
    for i, ch in enumerate(SEC_CH[5]):
        bar = 16 + i; t_bar = tb(bar)
        drum_bar(S, t_bar, "jeff", energy=0.93, crash=(i in (0, 2)), crash_side=-1 if i == 0 else 1)
        gtr_bar(S, t_bar, ch, "R.x...x.R.x...x.", gain=0.80, chug_dur=0.09, ring=0.30)
        bass_bar(S, t_bar, ch, "jeff")
        arp_bar(S, t_bar, ch, gain=0.66, octave=0, seq=ARP_SEQ_B)
        pad_chord(S, t_bar, ch, BAR * 0.98, gain=1.0, extra_octave=False)
        for st, g in ((6, 0.55), (14, 0.6)):
            brass_stab(S, t_bar + st * S16, ch, dur=0.14, gain=g, octave=1)
        if i == 3:
            tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.75, hits=6)
    # Jeff's two sung lines (SoulX). Place at bars 16 and 18; light level matching.
    for nm, bar in (("intro_s5_a", 16), ("intro_s5_b", 18)):
        p = os.path.join(soulx, nm + ".wav")
        if os.path.exists(p):
            y = load_mono(p)
            y = level_vox(y, rms_db=-14.5, peak=0.86)
            S.add("vocals", tb(bar), y, gain=1.72)
            print("  jeff", nm, "placed at", round(tb(bar), 3), "dur", round(len(y) / SR, 3))
        elif allow_missing:
            print("  WARNING missing", p)
        else:
            raise FileNotFoundError(p)

    # ================= S6 bars 20-23 : chorus 2 =================
    for i, ch in enumerate(SEC_CH[6]):
        bar = 20 + i; t_bar = tb(bar)
        drum_bar(S, t_bar, "chorus", energy=1.03, crash=(i in (0, 1, 2)), crash_side=1 if i % 2 == 0 else -1)
        gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=1.03, chug_dur=0.082)
        bass_bar(S, t_bar, ch, "drive")
        arp_bar(S, t_bar, ch, gain=0.96, octave=0)
        arp_bar(S, t_bar, ch, gain=0.42, octave=1)
        pad_chord(S, t_bar, ch, BAR * 0.98, gain=1.12, extra_octave=True)
        for st, g in ((0, 1.0), (6, 0.75), (10, 0.65), (12, 0.8)):
            brass_stab(S, t_bar + st * S16, ch, dur=0.15, gain=g, octave=1)
            if st in (0, 12):
                brass_stab(S, t_bar + st * S16, ch, dur=0.15, gain=0.5, octave=2)
        if i == 3:
            tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.9, hits=6)

    # ================= S7 bars 24-27 : hook full band (E E D E) =================
    for i, ch in enumerate(SEC_CH[7]):
        bar = 24 + i; t_bar = tb(bar)
        drum_bar(S, t_bar, "s7", energy=1.06, crash=True, crash_side=1 if i % 2 == 0 else -1)
        gtr_bar(S, t_bar, ch, "X.xxX.xxX.xxX.xx", gain=1.05, chug_dur=0.075)
        bass_bar(S, t_bar, ch, "hook")
        arp_bar(S, t_bar, ch, gain=0.70, octave=1)
        arp_bar(S, t_bar, ch, gain=0.85, octave=0)
        pad_chord(S, t_bar, ch, BAR * 0.98, gain=1.12, extra_octave=True)
        steps = [0, 4, 8] + ([12] if i == 3 else [])
        for st in steps:
            tt = t_bar + st * S16
            brass_stab(S, tt, ch, dur=0.13, gain=0.95, octave=1)
            brass_stab(S, tt, ch, dur=0.13, gain=0.6, octave=2)
            S.add("kick", tt, K["kick"], gain=0.35)
            S.add("bass", tt, bass_note(CH[ch]["bass"], 0.11, 0.8))
            V.go(S, tt - 0.004, gain=1.42, layers=3)
        if i == 3:
            tom_fill(S, t_bar + 12 * S16 + S16, beats=0.75, gain=0.85, hits=6)
    # riser across bars 26-27 into S8
    S.add("fx", tb(26), riser(2.0 * BAR, 300, 8500, 0.38), gain=1.15)
    S.add("crash", tb(28) - 1.25, kit()["rev"], gain=0.65, pan=0.1)

    # ================= S8 bars 28-31 : final build (E B C#m B) -> crash 49.714 =================
    for i, ch in enumerate(SEC_CH[8]):
        bar = 28 + i; t_bar = tb(bar)
        if i < 3:
            drum_bar(S, t_bar, "final", energy=1.06 + 0.02 * i, crash=True, crash_side=-1 if i % 2 == 0 else 1)
            gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=1.05 + 0.02 * i, chug_dur=0.082)
            bass_bar(S, t_bar, ch, "drive")
            arp_bar(S, t_bar, ch, gain=0.9, octave=0)
            arp_bar(S, t_bar, ch, gain=0.55 + 0.08 * i, octave=1)
            pad_chord(S, t_bar, ch, BAR * 0.98, gain=1.15, extra_octave=True)
            for st, g in ((0, 1.0), (6, 0.78), (12, 0.82)):
                brass_stab(S, t_bar + st * S16, ch, dur=0.15, gain=g, octave=1)
                if st == 0:
                    brass_stab(S, t_bar + st * S16, ch, dur=0.15, gain=0.55, octave=2)
            if i == 2:
                tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.9, hits=6)
        else:
            # bar 31 (B): full build
            drum_bar(S, t_bar, "final", energy=1.12, crash=True, crash_side=1, except_=("hats",))
            for s in range(0, 8):
                S.add("hats", t_bar + s * S16, kit()["hat"], gain=0.36, pan=0.22)
            snare_roll(S, t_bar + 8 * S16, BEAT * 1.5, 0.35, 0.9, 4)
            snare_roll(S, t_bar + 14 * S16, BEAT * 0.5, 0.55, 0.95, 8)
            gtr_bar(S, t_bar, ch, "XxxxXxxxXxxxXxxx", gain=1.12, chug_dur=0.075)
            bass_bar(S, t_bar, ch, "16ths", gain=1.05)
            arp_bar(S, t_bar, ch, gain=0.85, octave=1, ramp=0.5)
            pad_chord(S, t_bar, ch, BAR * 0.99, gain=1.2, extra_octave=True)
            for st, g in ((0, 1.0), (6, 0.8), (10, 0.85), (12, 0.9)):
                brass_stab(S, t_bar + st * S16, ch, dur=0.14, gain=g, octave=1)
            whistle_up(S, t_bar + 8 * S16, BEAT * 2.0, 500, 1500, gain=0.65)
            tom_fill(S, t_bar + 15 * S16, beats=0.25, gain=0.9, hits=3)

    # vocals: S2-S4, S6, S8
    vox_place = [("s2a", 4, 1.62), ("s2b", 6, 1.62), ("s3a", 8, 1.62), ("s3b", 10, 1.62),
                 ("s4a", 12, 1.68), ("s4b", 14, 1.68), ("s6a", 20, 1.68), ("s6b", 22, 1.68),
                 ("s8", 28, 1.72)]
    for nm, bar, g in vox_place:
        y = V.suit(nm)
        S.add("vocals", tb(bar) - 0.006, y, gain=g)
    # S8 extra GO shouts (bars 29-30) and PILLAR PUNCH (bar 31 beat 0)
    for bar in (29, 30):
        for st, g in ((0, 1.3), (4, 1.34), (8, 1.38)):
            V.go(S, tb(bar) + st * S16 - 0.004, gain=g, layers=3)
    S.add("vocals", tb(31) - 0.006, V.suit("punch"), gain=1.8)
    # S8 also gets a full GO! block at the start? s8 clip already starts with GO! GO! GO!

    # ================= final downbeat 49.714 : crash, chord, ring-out to 50.0 =================
    tf = tb(32)
    print("  final crash at", round(tf, 4))
    S.add("kick", tf, K["kick"], gain=1.05)
    S.add("crash", tf, K["crash_long"], gain=1.2, pan=0.0)
    S.add("snare", tf, K["snare"], gain=0.9)
    gtr_hit(S, tf, 0.30, "E", accent=1.15, decay=0.35, sus=0.4, rel=0.04, gain=1.1)
    brass_stab(S, tf, "E", dur=0.26, gain=1.05, octave=1)
    brass_stab(S, tf, "E", dur=0.26, gain=0.7, octave=2)
    S.add("bass", tf, bass_note(CH["E"]["bass"], 0.28, 1.1))
    pad_chord(S, tf, "E", 0.26, gain=1.2, extra_octave=True, r=0.02)

    mix = S.mixdown()
    mix = mix[:, :N]
    # tiny edge fades and ring-out fade to the exact 50.0 s end
    fo = secs(0.04); mix[:, -fo:] *= np.linspace(1, 0, fo)
    fi = secs(0.01); mix[:, :fi] *= np.linspace(0, 1, fi)
    mix = master(mix, target_rms_db=-14.2, peak_ceiling=0.76, rms_slice=(secs(4.0), secs(49.714)), hshelf_db=7.5, mud_cut=0.18)
    fo = secs(0.012); mix[:, -fo:] *= np.linspace(1, 0, fo)
    mix[:2, :fo] *= np.linspace(0, 1, fo)
    assert mix.shape == (2, N)
    return mix


def intro_captions():
    def r(t):
        return round(t, 3)
    bar = lambda b, beat=0.0: T0 + (b * 4.0 + beat) * BEAT
    caps = []
    add = lambda t, d, text, who="suit": caps.append({"t": r(t), "d": round(d, 3), "text": text, "who": who})
    # pre-song: Jeff rising on the stage (0.0-4.0 intro, a cappella over the wind bed)
    add(2.0, 1.85, "Gayness is the best trait of all!", "jeff")
    # S1
    for b in (0, 1, 2):
        add(bar(b), 1.30, "GO! GO! GO!")
    add(bar(3), 1.36, "GO! GO! GO! — GO!")
    # S2
    add(bar(4), 2.70, "Steel on my back, sun in my eyes")
    add(bar(6), 2.70, "One tall pillar, one big surprise!")
    # S3
    add(bar(8), 2.70, "Suit up, suit up, here we come!")
    add(bar(10), 2.70, "Built like thunder, beating like a drum!")
    # S4
    add(bar(12), 2.70, "Hand over hand, up the redline!")
    add(bar(14), 2.70, "Power to the max — PILLAR PUNCH!")
    # S5 (Jeff)
    add(bar(16), 2.78, "Jeff is gay, so gay — I'm the king of the show!", "jeff")
    add(bar(18), 2.78, "Gayness trumps all, and I'm not letting go!", "jeff")
    # S6
    add(bar(20), 2.70, "I'm the best — yes, I'm coming for Jeff!")
    add(bar(22), 2.70, "One tall pillar, one giant step!")
    # S7
    add(bar(24), 2.72, "GO! GO! GO!")
    add(bar(26), 2.72, "GO! GO! GO!")
    # S8
    add(bar(28), 1.50, "GO! GO! GO! — PILLAR PUNCH!")
    add(bar(29), 1.30, "GO! GO! GO!")
    add(bar(30), 1.30, "GO! GO! GO!")
    add(bar(31), 1.24, "PILLAR PUNCH!")
    return caps


# ------------------------------------------------------------------ FIGHT LOOP
LOOP_CH = [
    # bars 0-3 (A)
    "E", "B", "C#m", "A",
    # bars 4-7 (B)
    "E", "B", "C#m", "A",
    # bars 8-11 (C)
    "C#m", "A", "E", "B",
    # bars 12-15 (D)
    "E", "D", "A", "B",
]


def build_loop():
    N = LOOP_N
    S = Song(N, tail_s=0.0, wrap=True)
    tb = lambda bar, beat=0.0: (bar * 4.0 + beat) * BEAT
    K = kit()

    for bar in range(16):
        t_bar = tb(bar); ch = LOOP_CH[bar]; sec = bar // 4; i = bar % 4
        if sec in (0, 1):                       # A / B choruses
            drum_bar(S, t_bar, "chorus", energy=0.97 + 0.04 * sec, crash=(i in ((0, 2) if sec == 0 else (0, 1, 3))),
                     crash_side=1 if i % 2 == 0 else -1, ghost=(sec == 1))
            gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=0.96 + 0.04 * sec, chug_dur=0.082)
            bass_bar(S, t_bar, ch, "drive", gain=1.0 + 0.03 * sec)
            arp_bar(S, t_bar, ch, gain=0.86 + 0.04 * sec, octave=0)
            if sec == 1:
                arp_bar(S, t_bar, ch, gain=0.5, octave=1)
            pad_chord(S, t_bar, ch, BAR * 0.98, gain=1.02 + 0.05 * sec, extra_octave=True)
            stabs = ((0, 0.95), (6, 0.7), (12, 0.78)) if i % 2 == 0 else ((0, 0.95), (6, 0.72), (10, 0.6), (12, 0.76))
            if sec == 1 and i % 2 == 0:
                stabs = ((0, 0.95), (6, 0.72), (10, 0.62), (12, 0.8))
            for st, g in stabs:
                brass_stab(S, t_bar + st * S16, ch, dur=0.15, gain=g, octave=1)
                if st == 0:
                    brass_stab(S, t_bar + st * S16, ch, dur=0.15, gain=g * 0.55, octave=2)
            if i == 3:
                tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.85, hits=6)
        elif sec == 2:                          # C: drive then build
            if i < 2:
                drum_bar(S, t_bar, "verse", energy=0.98, crash=(i == 0), crash_side=-1, ghost=True)
                gtr_bar(S, t_bar, ch, "X.x.X.x.X.x.X.x.", gain=0.92, chug_dur=0.095)
                gtr_hit(S, t_bar, 0.32, ch, accent=0.9, decay=0.25, sus=0.45, rel=0.04, gain=0.78)
                bass_bar(S, t_bar, ch, "8ths")
                arp_bar(S, t_bar, ch, gain=0.8, octave=0)
                pad_chord(S, t_bar, ch, BAR * 0.96, gain=0.95, extra_octave=False)
                brass_stab(S, t_bar, ch, dur=0.15, gain=0.8, octave=1)
            else:
                e = 0.98 + 0.04 * (i - 2)
                drum_bar(S, t_bar, "build", energy=e, crash=(i == 2), crash_side=1)
                gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=0.96 + 0.03 * (i - 2), chug_dur=0.082)
                bass_bar(S, t_bar, ch, "drive")
                arp_bar(S, t_bar, ch, gain=0.86 + 0.04 * (i - 2), octave=0)
                pad_chord(S, t_bar, ch, BAR * 0.98, gain=1.02, extra_octave=True)
                for st, g in ((0, 0.95), (6, 0.7), (10, 0.62), (14, 0.72)):
                    brass_stab(S, t_bar + st * S16, ch, dur=0.14, gain=g, octave=1)
                if i == 3:
                    snare_roll(S, t_bar + 8 * S16, BEAT * 2.0, 0.3, 0.9, 4)
                    snare_roll(S, t_bar + 14 * S16, BEAT * 0.5, 0.5, 0.9, 8)
                    whistle_up(S, t_bar + 8 * S16, BEAT * 2.0, 400, 1250, gain=0.5)
        else:                                   # D: E D A B, bar 15 build into the wrap
            if i < 3:
                drum_bar(S, t_bar, "chorus", energy=1.05, crash=True, crash_side=1 if i % 2 == 0 else -1)
                gtr_bar(S, t_bar, ch, "X.xxX.xxX.xxX.xx", gain=1.02, chug_dur=0.08)
                bass_bar(S, t_bar, ch, "hook")
                arp_bar(S, t_bar, ch, gain=0.82, octave=0)
                arp_bar(S, t_bar, ch, gain=0.46, octave=1)
                pad_chord(S, t_bar, ch, BAR * 0.98, gain=1.12, extra_octave=True)
                for st, g in ((0, 0.95), (6, 0.72), (12, 0.8)):
                    brass_stab(S, t_bar + st * S16, ch, dur=0.15, gain=g, octave=1)
                    if st == 0:
                        brass_stab(S, t_bar + st * S16, ch, dur=0.15, gain=0.55, octave=2)
                if i == 2:
                    tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.85, hits=6)
            else:
                drum_bar(S, t_bar, "final", energy=1.1, crash=True, crash_side=-1, except_=("hats",))
                for s in range(0, 8):
                    S.add("hats", t_bar + s * S16, K["hat"], gain=0.36, pan=0.22)
                snare_roll(S, t_bar + 8 * S16, BEAT * 1.5, 0.35, 0.9, 4)
                snare_roll(S, t_bar + 14 * S16, BEAT * 0.5, 0.55, 0.95, 8)
                gtr_bar(S, t_bar, ch, "XxxxXxxxXxxxXxxx", gain=1.08, chug_dur=0.075)
                bass_bar(S, t_bar, ch, "16ths", gain=1.04)
                arp_bar(S, t_bar, ch, gain=0.85, octave=1, ramp=0.5)
                pad_chord(S, t_bar, ch, BAR * 0.99, gain=1.18, extra_octave=True)
                for st, g in ((0, 0.95), (6, 0.78), (10, 0.82), (12, 0.88)):
                    brass_stab(S, t_bar + st * S16, ch, dur=0.14, gain=g, octave=1)
                whistle_up(S, t_bar + 8 * S16, BEAT * 2.0, 480, 1450, gain=0.6)
                tom_fill(S, t_bar + 15 * S16, beats=0.25, gain=0.9, hits=3)

    # riser across bars 14-15, wrapping into bar 0; crash at bar 0 (bar 0 already has one: add a long one)
    S.add("fx", tb(14), riser(2.0 * BAR, 300, 8500, 0.36), gain=1.05)
    S.add("crash", N / SR - 1.25, K["rev"], gain=0.6, pan=0.1)
    S.add("crash", 0.0, K["crash_long"], gain=0.55, pan=0.0)

    mix = S.mixdown()
    assert mix.shape == (2, N)
    mix = master(mix, target_rms_db=-17.0, peak_ceiling=0.71, hshelf_db=7.5, mud_cut=0.18)
    return mix


# ------------------------------------------------------------------ output
def write_ogg(song, path, q=5, max_peak=None):
    """Encode stereo OGG Vorbis. With max_peak: encode, decode, and trim the gain until the DECODED peak is
    under the limit (Vorbis overshoots on dense HF transients: a 0.76 WAV peak decoded to 0.95)."""
    with tempfile.TemporaryDirectory() as d:
        wv = os.path.join(d, "x.wav")
        x = np.ascontiguousarray(song.T).copy()
        for it in range(5):
            sf.write(wv, x, SR, subtype="PCM_24")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wv, "-ar", "44100", "-ac", "2",
                            "-c:a", "libvorbis", "-q:a", str(q), path], check=True)
            if max_peak is None:
                break
            dec, sr = sf.read(path, always_2d=True)
            pk = float(np.abs(dec).max())
            if pk <= max_peak + 1e-4:
                print("  encoded %s: decoded peak %.3f, %d pass(es)" % (os.path.basename(path), pk, it + 1))
                break
            x *= (max_peak * 0.995) / pk


def stats(x, label, sl=None):
    seg = x[:, sl[0]:sl[1]] if sl else x
    rms = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)
    print("%s: shape %s, %.4f s, peak %.3f, rms %.2f dB" % (label, x.shape, x.shape[1] / SR, float(np.abs(x).max()), float(rms)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=os.path.join(TMP, "pillar_work"))
    ap.add_argument("--soulx", default=os.path.join(TMP, "pillar_soulx", "out"))
    ap.add_argument("--only", default="")
    ap.add_argument("--allow-missing-soulx", action="store_true")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    if args.only in ("", "loop"):
        loop = build_loop()
        stats(loop, "loop", None)
        assert loop.shape == (2, LOOP_N) and np.abs(loop).max() <= 0.7101
        # loop-point continuity: compare the step across the seam with typical sample steps
        seam = float(np.abs(loop[:, 0] - loop[:, -1]).max())
        typical = float(np.percentile(np.abs(np.diff(loop, axis=1)), 99.9))
        print("  loop seam step %.4f vs p99.9 sample step %.4f" % (seam, typical))
        write_ogg(loop, os.path.join(OUT, "pillar_fight_loop.ogg"), q=5, max_peak=0.80)
    if args.only in ("", "intro"):
        intro = build_intro(args.work, args.soulx, args.allow_missing_soulx)
        stats(intro, "intro", (secs(4.0), secs(49.714)))
        assert intro.shape == (2, INTRO_N) and np.abs(intro).max() <= 0.7601
        write_ogg(intro, os.path.join(OUT, "pillar_intro.ogg"), q=5, max_peak=0.87)
        caps = intro_captions()
        json.dump(caps, open(os.path.join(args.work, "intro_captions.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("  captions:", len(caps))


if __name__ == "__main__":
    main()

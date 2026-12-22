"""Build the two Pillar of Jeff songs, revision 4 (134.4 BPM = 0.8 x 168; vocal-forward thin mix).

  godot/hula/audio/pillar/pillar_intro.ogg        150.5714 s stereo: 0-22 Act 1 (no beat) + 72 bars (9 x 8-bar sections)
  godot/hula/audio/pillar/pillar_fight_loop.ogg   16 bars = 28.571428571 s = exactly 1,260,000 samples, seamless wrap

Revision 5 (user lyric sheet + pace): intro lyrics for Act 1, s1 line 2, s2 line 2, s3 tower taunts and
s5/s6 hero lines (s2a, s2b, s3c, s3b) updated; Jeff takes re-rendered by soulx_meta5.py -> WORK/soulx5/out, hero SUIT
WAVs re-rendered by build_vox_piper.py --suit-song. Marks/length/caption times unchanged (28 captions).
Voice split (revision 4): Jeff = SoulX-Singer (Act 1, s1, s2, s3 tower taunts, s4 GO cards, s9 first two GO cards);
HERO = SUIT robot voice (Piper ryan-high + robotize chain, WORK/suit_song/*.wav from build_vox_piper.py --suit-song)
for every first-person hero line: s5, the 4-line choruses s6 + s8, s7 (incl. "Thrusters on!"), and the s9
"Die you idol!". Captions mark hero lines who="suit".
Writes WORK/intro_captions.json, WORK/intro_marks.json.

Usage: python build_songs.py [--work DIR] [--soulx2 DIR] [--soulx1 DIR] [--only intro|loop] [--no-vox]
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np, soundfile as sf, librosa

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from synthlib import *

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "godot", "hula", "audio", "pillar")
TMP = os.path.join(os.environ.get("TEMP", "."), "opencode")

T0 = 22.0
BAR_S = 4.0 * BEAT                         # 1.7857142857 s
INTRO_BARS = 72
N_INTRO = int(round(T0 * SR)) + INTRO_BARS * 78750      # 970200 + 5670000 = 6,640,200 samples = 150.5714 s
LOOP_BARS = 16
LOOP_N = LOOP_BARS * 78750                 # 1,260,000 samples = 28.571428571 s
TARGET_BALANCE_DB = 5.5                    # vocal RMS above the music bed during sung lines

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
        else:
            acc = 1.0 if c == "X" else 0.70
            gtr_hit(S, t, chug_dur, chord, accent=acc, decay=0.04, sus=0.30, rel=0.025, gain=gain)


BASS_PAT = {
    "drive": [(0, 0), (2, 0), (4, 12), (6, 0), (8, 0), (10, 12), (12, 0), (14, 7)],
    "8ths":  [(0, 0), (2, 0), (4, 0), (6, 12), (8, 0), (10, 0), (12, 0), (14, 12)],
    "jeff":  [(0, 0), (2, 0), (4, 0), (6, 0), (8, 12), (10, 0), (12, 0), (14, 7)],
    "hook":  [(0, 0), (2, 0), (4, 0), (6, 12), (8, 0), (10, 0), (12, 12), (14, 7)],
}


def bass_note(m, dur, gain=1.0):
    n = secs(dur + 0.03) + 1
    e = env_adsr(n, dur, 0.003, 0.09, 0.62, 0.025)
    w = 0.55 * saw(midi(m), n, 0, 18) + 0.28 * square(midi(m + 12), n, 3.0, 9) + 0.80 * sine(midi(m), n)
    return w * e * gain


def bass_bar(S, t_bar, chord, pat="drive", gain=1.0):
    root = CH[chord]["bass"]
    for step, off in BASS_PAT[pat]:
        g = gain * (1.0 if step % 4 == 0 else 0.86)
        S.add("bass", t_bar + step * S16, bass_note(root + off, 0.190 if off == 0 else 0.145, g), pan=0.0)


ARP_SEQ = [0, 1, 2, 3, 2, 1, 2, 3, 0, 1, 2, 3, 2, 3, 2, 1]
ARP_SEQ_B = [0, 2, 1, 3, 2, 1, 3, 2, 0, 2, 1, 3, 2, 3, 1, 2]


def arp_note(m, dur=0.105, gain=1.0):
    n = secs(dur + 0.05) + 1
    e = env_adsr(n, dur, 0.002, 0.05, 0.18, 0.05)
    w = 0.75 * square(midi(m), n, 0, 9) + 0.5 * saw(midi(m), n, 4.0, 14)
    return w * e * gain


def arp_bar(S, t_bar, chord, gain=1.0, octave=0, seq=ARP_SEQ, ramp=0.0, every=1):
    hi = CH[chord]["high"]
    for i, idx in enumerate(seq):
        if i % every:
            continue
        m = hi[idx] + 12 * octave
        g = gain * (1.0 if i % 4 == 0 else 0.78) * (1.0 + ramp * i / 15.0)
        pan = -0.32 if i % 2 == 0 else 0.32
        S.add("arp", t_bar + i * S16, arp_note(m, gain=g), pan=pan)


def pad_chord(S, t, chord, dur, gain=1.0, extra_octave=False, a=0.14, d=0.5, s=0.8, r=0.30, notes=None, max_h=12):
    notes = list(notes or CH[chord]["triad"])
    if extra_octave:
        notes = notes + [notes[0] + 12]
    n = secs(dur + r) + 1
    L = np.zeros(n); R = np.zeros(n)
    for m in notes:
        fl, fr = supersaw(midi(m), dur, a=a, d=d, s=s, r=r, detunes=(-9.0, 0.0, 9.0), max_h=max_h, vib=0.8)
        k = min(n, len(fl))
        L[:k] += fl[:k]; R[:k] += fr[:k]
    g = gain / len(notes) * 1.5
    S.add("pad", t, np.stack([L * g, R * g]))


def brass_stab(S, t, chord, dur=0.18, gain=1.0, octave=1):
    notes = CH[chord]["triad"]
    n = secs(dur + 0.08) + 1
    L = np.zeros(n); R = np.zeros(n)
    for m in notes:
        fl, fr = supersaw(midi(m + 12 * octave), dur, a=0.014, d=0.10, s=0.45, r=0.08, detunes=(-8.0, 0.0, 8.0), max_h=18, vib=0.0)
        k = min(n, len(fl))
        L[:k] += fl[:k]; R[:k] += fr[:k]
    g = gain / len(notes) * 1.6
    S.add("brass", t, np.stack([L * g, R * g]))


def lead_note(S, t, midi_n, dur, gain=1.0):
    y = note(midi(midi_n), dur, kind="saw", a=0.008, d=0.18, s=0.55, r=0.05, max_h=18, vib=0.5)
    y += 0.35 * note(midi(midi_n + 12), dur, kind="sq", a=0.008, d=0.12, s=0.4, r=0.05, max_h=7)
    S.add("lead", t, y, gain=gain)


# ------------------------------------------------------------------ drums
KIT = None


def kit():
    global KIT
    if KIT is None:
        KIT = dict(kick=d_kick(), snare=d_snare(), snare_ghost=d_snare(0.16, 0.6), hat=d_hat(False), ohat=d_hat(True),
                   crash=d_crash(2.4), tom_h=d_tom(165), tom_m=d_tom(125), tom_l=d_tom(92))
    return KIT


DRUM_KINDS = {
    "verse":  ([0, 6, 8], [4, 12], [0, 2, 4, 6, 8, 10, 12, 14], [], 0.62),
    "build":  ([0, 4, 8, 12], [4, 12], [0, 2, 4, 6, 8, 10, 12, 14], [], 0.55),
    "chorus": ([0, 6, 8, 10], [4, 12], [0, 2, 4, 6, 8, 10, 12, 14], [14], 0.58),
    "jeff":   ([0, 6, 8, 14], [4, 12], [0, 2, 4, 6, 8, 10, 12, 14], [10], 0.62),
    "hook":   ([0, 4, 8, 12], [4, 12], [0, 2, 4, 6, 8, 10, 12, 14], [14], 0.60),
    "final":  ([0, 4, 8, 12], [4, 12], [0, 2, 4, 6, 8, 10, 12, 14], [14], 0.60),
}


def drum_bar(S, t_bar, kind, energy=1.0, crash=True, crash_side=1, snare=True, except_=(), ghost=False, hats_every=1):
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
            if s in os_ or (s // 2) % hats_every:
                continue
            g = hg * energy * (1.0 if s % 4 == 0 else (0.72 if s % 2 == 0 else 0.5))
            S.add("hats", t_bar + s * S16, K["hat"], gain=g, pan=0.22)
        for s in os_:
            S.add("hats", t_bar + s * S16, K["ohat"], gain=hg * 1.2 * energy, pan=0.22)
    if crash:
        S.add("crash", t_bar, K["crash"], gain=0.9 * energy, pan=0.22 * crash_side)


def tom_fill(S, t_start, beats=1.0, gain=1.0, hits=6):
    K = kit()
    names = ["tom_h", "tom_h", "tom_m", "tom_m", "tom_l", "tom_l"]
    pans = {"tom_h": -0.3, "tom_m": 0.0, "tom_l": 0.3}
    dt = beats * BEAT / hits
    for k in range(hits):
        nm = names[k % len(names)] if hits == 6 else names[min(5, k * 6 // hits)]
        S.add("toms", t_start + k * dt, K[nm], gain=gain * (0.72 + 0.28 * k / max(1, hits - 1)), pan=pans[nm])


def snare_roll(S, t_start, dur, g0=0.25, g1=0.85, div=4):
    K = kit()
    n = int(round(dur / (BEAT / div)))
    for k in range(n):
        g = g0 + (g1 - g0) * (k / max(1, n - 1)) ** 1.3
        S.add("snare", t_start + k * BEAT / div, K["snare"], gain=g)


def crash_at(S, t, gain=1.0, pan=0.0):
    S.add("crash", t, kit()["crash"], gain=gain, pan=pan)


# ------------------------------------------------------------------ vocals (Jeff = SoulX, hero = SUIT)
def load_mono(path, sr=SR):
    y, s = sf.read(path)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if s != sr:
        y = librosa.resample(y.astype(np.float32), orig_sr=s, target_sr=sr)
    return y.astype(np.float64)


def level_vox(y, rms_db=-15.0, peak=0.90):
    rms = np.sqrt(np.mean(y[np.abs(y) > 1e-4] ** 2))
    y = y * (10 ** (rms_db / 20) / (rms + 1e-9))
    pk = np.abs(y).max()
    if pk > peak:
        y = y * (peak / pk)
    return y


class Vox:
    """Jeff's SoulX takes: first directory that holds <name>.wav wins (build_intro: soulx4, soulx3, soulx2, soulx1)."""

    def __init__(self, dirs):
        self.dirs = dirs; self.cache = {}
        self.sr_needed = set()

    def path(self, name):
        for d in self.dirs:
            p = os.path.join(d, name + ".wav")
            if os.path.exists(p):
                return p
        return None

    def get(self, name):
        if name not in self.cache:
            p = self.path(name)
            if p is None:
                return None
            self.cache[name] = level_vox(load_mono(p), rms_db=-15.0)
        return self.cache[name]

    def go(self, S, t, name="go3", gain=1.0, echo=True):
        y = self.get(name)
        if y is None:
            print("  WARNING missing vox", name); return
        S.add("vocals", t, y, gain=gain)
        if echo:                                   # stadium echo on the hooks (drier than the dry line)
            for k, (dt, g, pan) in enumerate(((0.29, 0.26, -0.45), (0.58, 0.10, 0.45))):
                S.add("vocals", t + dt, y, gain=gain * g, pan=pan)


class SuitVox:
    """Hero SUIT takes (Piper ryan-high + robotize chain): WORK/suit_song/<id>.wav, level-matched like the SoulX takes."""

    def __init__(self, d):
        self.d = d; self.cache = {}

    def get(self, name):
        if name not in self.cache:
            p = os.path.join(self.d, name + ".wav")
            if not os.path.exists(p):
                return None
            self.cache[name] = level_vox(load_mono(p), rms_db=-15.0)
        return self.cache[name]


# ------------------------------------------------------------------ INTRO
SEC_CH = {
    0: ["E", "E", "E", "E", "E", "E", "D", "E"],
    1: ["E", "B", "C#m", "A"] * 2,
    2: ["A", "B", "C#m", "B"] * 2,
    3: ["E", "B", "C#m", "A"] * 2,
    4: ["C#m", "A", "E", "B"] * 2,
    5: ["E", "B", "C#m", "A"] * 2,
    6: ["E", "E", "E", "E", "E", "E", "D", "B"],
    7: ["E", "B", "C#m", "A", "E", "B", "A", "B"],
    8: ["E", "E", "E", "E", "E", "D", "E", "E"],
}
SECTION_IDS = ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9"]

# revision-3 order: slot -> old arrangement id (0=S1 hook, 1=S2 verse, 2=S3 pre, 3=S4 chorus, 4=S5 Jeff feat,
# 5=S6 chorus2, 6=S7 groove+break, 7=S8 reprise, 8=S9 finale). s1..s9 slots = 0..8.
ARR = [4, 7, 6, 0, 1, 2, 3, 5, 8]
# Jeff sung lines (SoulX): (slot, half 0/1) -> vox id.  slot0 = intro_s5_a (v1) + intro_s5_b (rev5 soulx5 take);
# slot1 = a1 (old slow take, unchanged 36.286 line) + s2b_v5 (rev5 "I am the king — and I'm ten feet tall!").
# Act 1 (14.6) uses a1_v5 (rev5 lyric).  slot2 = 4 tower taunts ts3_1..4 (rev5 takes in soulx5/out).
LINES = {
    (0, 0): "intro_s5_a", (0, 1): "intro_s5_b",
    (1, 0): "a1", (1, 1): "s2b_v6",
}
# HERO lines (SUIT robot voice, WORK/suit_song/<wav>.wav from build_vox_piper.py --suit-song):
# (bar, wav id, display text, caption duration).  s5 = bars 32, 36; s6 = 4-line chorus bars 40, 42, 44, 46;
# s7 = bars 48, 52; s8 = 4-line chorus bars 56, 58, 60, 62.  One line per 2-bar slot (3.5714 s) in the choruses.
# rev 5 user lyric sheet changed s2a, s2b, s3c, s3b.
HERO_LINES = [
    (32, "s2a", "Where did I get this suit? Oh well, let's climb!", 5.9),
    (36, "s2b", "Up the tall pillar, a gay fucking guy!", 5.9),
    (40, "s3a", "Suit up, suit up, here I come!", 3.4),
    (42, "s3c", "My cock throbbing, watch it grow!", 3.4),
    (44, "s3b", "I'm so hard, but not for this idol!", 3.4),
    (46, "s3d", "I'm so horny, these powerful guns!", 3.4),
    (48, "s4a", "Hand on my dick, up the pillar!", 5.9),
    (52, "s4b", "Power to the max, up through the roof!", 5.9),
    (56, "s6a", "I'm the best — yes, I'm coming for Jeff!", 3.4),
    (58, "s6c", "Ten feet tall? I'm not impressed!", 3.4),
    (60, "s6b", "One tall pillar, one annoying fag!", 3.4),
    (62, "s6d", "Thrusters on, take the crown!", 3.4),
]
# rev 7: s9 finale "Die you idol!" (SUIT voice, suit_song die_idol) starts this many seconds after the bar-68 downbeat
DIE_IDOL_AT = 1.55
# rev 8: Jeff slaps him off the stage on beat 23 of s9 and says OFF_STAGE; he lands in the chair on the final crash (bar 71) and says MY_ASS
OFF_STAGE_AT = 24.0      # beats after the s9 downbeat
MY_ASS_AT = 28.7
# rev 5 user lyric sheet tower taunts (SoulX ts3_1..4 takes in soulx5/out)
TOWER_TEXT = [
    "I am ten feet tall tall tall!",
    "Eat my robot anus!",
    "Try to climb, I'll shit you right down!",
    "I could shit a rainbow, bow down!",
]


def sec_t(s, half=0):
    return T0 + s * 8 * BAR_S + half * 4 * BAR_S


def build_intro(work, soulx3, soulx2, soulx1, no_vox=False):
    N = N_INTRO
    S = Song(N, tail_s=1.5)
    # Jeff SoulX takes, first hit wins: soulx8 = rev-6 lyric sheet 2026-12-21 (ALL intro lines, see soulx_meta8.py); older dirs = fallbacks;
    # (rev 5 comment:) soulx5 = rev-5 lyric sheet (a1_v5, intro_s5_b, s2b_v5, ts3_1..4);
    # soulx4 = rev-4 pace re-renders; soulx3 = tower taunts/taunts; soulx2 = a1 (36.286), go1, go3; soulx1 = intro_s5_a
    V = Vox([os.path.join(work, "soulx8", "out"), os.path.join(work, "soulx5", "out"), os.path.join(work, "soulx4", "out"), soulx3, soulx2, soulx1])
    SV = SuitVox(os.path.join(work, "suit_song"))  # HERO lines: Piper ryan-high + robot chain (new WAVs)
    K = kit()

    def tb(bar, beat=0.0):
        return T0 + bar * BAR_S + beat * BEAT

    def sweep(f):
        return 2 * np.pi * np.cumsum(f) / SR

    # ================= ACT 1 : 0.0 - 22.0 (no beat) =================
    # night wind (0-22) + low drone
    n = secs(22.3); t = np.arange(n) / SR
    wenv = np.clip(t / 1.2, 0, 1) * np.clip((21.6 - t) / 1.6, 0, 1) * (0.75 + 0.25 * np.clip((t - 9.0) / 2.0, 0, 1))
    for ch, pan in ((0, -0.6), (1, 0.6)):
        nz = bp(rng.standard_normal(n), 260, 1100, 2) + 0.5 * lp(rng.standard_normal(n), 240, 2)
        wob = 0.60 + 0.40 * np.sin(2 * np.pi * 0.27 * t + ch * 1.9) * np.sin(2 * np.pi * 0.17 * t + 0.5 + ch)
        S.add("fx", 0.0, nz * wenv * wob, gain=0.50, pan=pan)
    tdr = np.arange(secs(20.6)) / SR
    denv = np.clip(tdr / 2.5, 0, 1) * np.clip((20.2 - tdr) / 2.0, 0, 1)
    dr = (0.55 * sine(midi(28), len(tdr)) + 0.50 * 0.5 * (saw(midi(40), len(tdr), -5, 12) + saw(midi(40), len(tdr), 5, 12))
          + 0.34 * saw(midi(47), len(tdr), 0, 10)) * denv * (1.0 + 0.07 * np.sin(2 * np.pi * 0.7 * tdr))
    dr = lp(dr, 700, 2)
    S.add("drone", 0.0, np.stack([dr, np.roll(dr, 260)]), gain=0.75)

    # 1.5 - 8.8 : heavy stone+metal machinery lift rumble/grind, settling thud ~8.75-9.05
    m = secs(7.45); t = np.arange(m) / SR; u = t / 7.45
    env = np.clip(t / 0.7, 0, 1) * (0.20 + 0.80 * u ** 1.5) * np.clip((7.30 - t) / 0.35, 0, 1)
    rum = lp(rng.standard_normal(m), 75, 3) * 1.2 + bp(rng.standard_normal(m), 70, 360, 2) * 0.8
    grind_am = 0.55 + 0.45 * np.sin(2 * np.pi * (8.0 + 3.0 * u) * t + 2.0 * np.sin(2 * np.pi * 1.3 * t))
    f_low = 31.0 * (1.0 + 0.85 * u) * (1.0 + 0.04 * np.sin(2 * np.pi * 5.0 * t))
    phl = 2 * np.pi * np.cumsum(f_low) / SR
    low = np.sin(phl) * 0.9 + 0.35 * np.sin(2 * phl) + 0.22 * np.sin(3 * phl) + 0.12 * np.sin(4 * phl)
    # metal groans: two narrow resonances sliding up and down, gated by the grind envelope
    g1 = bp(rng.standard_normal(m), 170, 330, 1) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.7 * t + 1.0))
    g2 = bp(rng.standard_normal(m), 380, 640, 1) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.43 * t + 2.0))
    rumble = (rum * grind_am * 0.9 + low * 0.8 + g1 * 0.55 + g2 * 0.32) * env
    S.add("fx", 1.5, np.tanh(0.9 * rumble) / 0.9, gain=0.36)
    # settling thud 8.75 + debris
    tm = secs(0.46); tt_ = np.arange(tm) / SR
    thud = np.sin(sweep(34.0 + 62.0 * np.exp(-tt_ / 0.045))) * np.exp(-tt_ / 0.16) * np.minimum(1, tt_ / 0.004)
    thud += 0.6 * lp(rng.standard_normal(tm), 420, 2) * np.exp(-tt_ / 0.09)
    thud = np.tanh(1.6 * thud) / 1.6
    S.add("fx", 8.72, thud, gain=0.50)
    for k in range(9):                              # debris pebbles settling 8.78-9.15
        t0 = 8.80 + rng.uniform(0, 0.36); ln = int(rng.uniform(0.012, 0.035) * SR); tl = np.arange(ln) / SR
        peb = bp(rng.standard_normal(ln), rng.uniform(600, 1400), rng.uniform(2200, 4200), 2) * np.exp(-tl / 0.005)
        S.add("fx", t0, peb, gain=0.42 * rng.uniform(0.10, 0.24) * (1 - (t0 - 8.8) / 0.5), pan=rng.uniform(-0.5, 0.5))

    # 9.2 - 10.0 : power hum + electric flicker/sparks (stage lights stutter on)
    mh = secs(9.6); th = np.arange(mh) / SR
    henv = np.clip(th / 0.06, 0, 1) * (0.55 + 0.45 * np.exp(-np.maximum(th - 0.25, 0) / 1.6)) * np.clip((9.3 - th) / 0.9, 0, 1) \
        + np.clip(th / 0.02, 0, 1) * np.clip((9.55 - th) / 0.3, 0, 1) * 0.85
    hum = (np.sin(2 * np.pi * 60 * th) + 0.45 * np.sin(2 * np.pi * 120 * th) + 0.22 * np.sin(2 * np.pi * 180 * th) + 0.15 * np.sin(2 * np.pi * 240 * th))
    hum = lp(hum, 500, 2) * henv * (1.0 + 0.10 * np.sin(2 * np.pi * 31 * th))
    S.add("fx", 9.15, hum, gain=0.18)
    for k, (ts, f0, f1, dur, g) in enumerate([(9.20, 2400, 800, .07, .38), (9.29, 3100, 1100, .05, .26), (9.37, 1900, 700, .09, .34),
                                              (9.44, 2900, 900, .05, .22), (9.52, 2200, 650, .08, .30), (9.61, 3400, 1200, .04, .20),
                                              (9.70, 2000, 700, .09, .32), (9.79, 2700, 800, .05, .22), (9.88, 2300, 900, .08, .26),
                                              (9.97, 3000, 1000, .05, .20)]):
        ms = int(dur * SR); tz = np.arange(ms) / SR; uz = tz / dur
        z = (np.sin(sweep(f0 * (f1 / f0) ** uz)) + 0.6 * np.sin(sweep(f0 * 2.02 * (f1 / f0) ** uz))) * np.exp(-tz / (dur * 0.4))
        z *= 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 120 * tz))
        z += hp(rng.standard_normal(ms), 3000) * np.exp(-tz / 0.004) * 1.1
        z[:int(0.001 * SR)] *= np.linspace(0, 1, int(0.001 * SR))
        S.add("fx", ts, np.tanh(1.4 * z) , gain=0.45 * g, pan=(-0.45 if k % 2 else 0.45) * (0.6 + 0.4 * (k / 10)))

    # 10.0 - 20.4 : soft warm pad + distant choir "ooh" (10-14.6); Jeff's slow line over it at 14.6
    # warm pad: E(add9)-ish soft swell
    for tt0, dur, g in ((10.0, 4.6, 0.9), (14.6, 5.8, 0.8)):
        pad_chord(S, tt0, "E", dur, gain=g * 0.34, extra_octave=False, a=0.9, d=1.2, s=0.85, r=1.2, notes=(52, 59, 64, 66), max_h=9)
    # distant choir "ooh": vowel-like formant stack, quiet
    mc = secs(4.8); tc = np.arange(mc) / SR; uc = tc / 4.8
    cenv = np.sin(np.pi * np.clip(uc * 1.02, 0, 1)) ** 0.8 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.31 * tc))
    choir = np.zeros(mc)
    for f0c, det in ((midi(52), -5), (midi(52), 6), (midi(59), -4), (midi(59), 5), (midi(64), -3), (midi(64), 4), (midi(67), 0)):
        choir += saw(f0c, mc, det, 10) * (1.0 + 0.006 * np.sin(2 * np.pi * 5.1 * tc + det))
    # "ooh" formants: F1 ~ 320 Hz, F2 ~ 700 Hz (low, rounded) plus a touch of air
    cho = bp(choir, 250, 520, 2) * 1.0 + bp(choir, 560, 950, 2) * 0.45 + lp(choir, 200, 2) * 0.35
    cho = cho * cenv
    S.add("pad", 10.0, np.stack([cho, np.roll(cho, 240)]), gain=0.20)

    # 22.0 drop prep (20.6 - 22.0): whoosh riser + chord swell + reverse cymbal, crash on 22.0
    S.add("fx", 20.55, riser(1.45, 280, 6500, 0.28), gain=0.80)
    for i in range(4):                              # chord swell riser (E major, rising supersaw)
        fl, fr = supersaw(midi(52 + (0, 4, 7, 12)[i]), 1.45, a=0.85, d=0.2, s=0.95, r=0.04, detunes=(-10.0, 0.0, 10.0), max_h=14, vib=0.0)
        S.add("fx", 20.55, np.stack([fl, fr]), gain=0.16)
    rev = d_crash(1.45)[::-1].copy(); rev[:int(0.01 * SR)] *= np.linspace(0, 1, int(0.01 * SR)); rev[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    S.add("crash", 22.0 - 1.45, rev, gain=0.42, pan=-0.1)
    crash_at(S, T0, gain=1.0, pan=0.0)

    # Jeff Act-1 line at 14.6 (rev5 take a1_v5: "I'm not dead mother fucker. I'm gayest of all!", dry + short hall reverb)
    if not no_vox:
        ya = V.get("a1_v5")
        if ya is not None:
            S.add("vocals", 14.6 - 0.004, ya, gain=1.0)
            irn = secs(1.1); ti = np.arange(irn) / SR
            for ch, pan in ((0, -0.4), (1, 0.4)):
                ir = rng.standard_normal(irn) * np.exp(-ti / 0.30) * np.clip(ti / 0.015, 0, 1)
                ir = lp(hp(ir, 280, 2), 4800, 2); ir /= np.sqrt(np.sum(ir ** 2))
                wet = np.convolve(ya, ir)[:len(ya) + irn]
                S.add("vocals", 14.6 - 0.004, wet, gain=0.24, pan=pan)
        else:
            print("  WARNING missing a1 take")

    # ================= SONG : 72 bars from 22.0 =================
    for bar in range(INTRO_BARS):
        s, i = bar // 8, bar % 8
        a = ARR[s]                                    # old arrangement id spliced into this slot
        t_bar = tb(bar); ch = SEC_CH[a][i]
        # clean joins at new section starts: crash + short riser where the old arrangement had none
        if i == 0 and s in (2, 3, 8):
            crash_at(S, t_bar, gain=0.95 if a == 3 else 0.72, pan=0.0)
            S.add("fx", t_bar - 0.95, riser(0.95, 380, 7000, 0.28), gain=0.72 if a == 3 else 0.52)
        # ---------------- S1 / S7 first half / S9 : hook bars with GO! cards
        if (a == 0 and i % 2 == 0) or (a == 6 and i < 4) or (a == 8 and i < 6):
            is_card = True
        else:
            is_card = False
        if is_card:
            # GO! GO! GO! card bar: stop-time hits on beats 0, 1, 2 with chord stabs, light hats/bass after
            for bt in (0.0, 1.0, 2.0):
                tt_ = t_bar + bt * BEAT
                S.add("kick", tt_, K["kick"], gain=0.90)
                S.add("snare", tt_, K["snare"], gain=0.70)
                gtr_hit(S, tt_, 0.13, ch, accent=1.0, decay=0.08, sus=0.35, rel=0.04, gain=1.0)
                S.add("bass", tt_, bass_note(CH[ch]["bass"], 0.15, 1.0))
                brass_stab(S, tt_, ch, dur=0.14, gain=0.75, octave=1)
            for st in range(0, 16, 2):                  # soft 8th hats under the shouts
                S.add("hats", t_bar + st * S16, K["hat"], gain=0.32 if st else 0.45, pan=0.22)
            arp_bar(S, t_bar, ch, gain=0.55, octave=0)
            pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.75)
            continue
        # ---------------- instrumental bars by section
        if a == 0:                                    # S1 off-bars 1,3,5 and turnaround 7
            if i < 7:
                k = "hook" if i in (3, 5) else "verse"
                drum_bar(S, t_bar, k, energy=0.92, crash=False, ghost=True)
                gtr_bar(S, t_bar, ch, "X.x.X.x.X.x.X.x.", gain=0.92, chug_dur=0.11)
                bass_bar(S, t_bar, ch, "8ths")
                arp_bar(S, t_bar, ch, gain=0.62, octave=0, every=2)
                pad_chord(S, t_bar, ch, BAR_S * 0.94, gain=0.70)
            else:                                     # bar 7 turnaround into S2
                drum_bar(S, t_bar, "chorus", energy=0.95, crash=True)
                gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=0.95)
                bass_bar(S, t_bar, ch, "drive")
                arp_bar(S, t_bar, ch, gain=0.62, octave=0)
                pad_chord(S, t_bar, ch, BAR_S * 0.96, gain=0.76)
                tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.8)
            continue
        if a in (1, 2, 3, 4, 5, 7):                  # verse / build / chorus / feature / chorus / reprise
            if a == 1:                                # S2 verse
                drum_bar(S, t_bar, "verse", energy=0.88, crash=(i == 0), ghost=True)
                gtr_bar(S, t_bar, ch, "X.x.X.x.X.x.X.x.", gain=0.88, chug_dur=0.11)
                bass_bar(S, t_bar, ch, "8ths")
                arp_bar(S, t_bar, ch, gain=0.60, octave=0, every=2)
                pad_chord(S, t_bar, ch, BAR_S * 0.94, gain=0.72)
                if i == 7:
                    tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.75)
            elif a == 2:                              # S3 pre-chorus
                drum_bar(S, t_bar, "build", energy=0.86 + 0.02 * i, crash=(i in (0, 4)), crash_side=1 if i < 4 else -1)
                gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=0.86 + 0.02 * i, chug_dur=0.095)
                bass_bar(S, t_bar, ch, "drive")
                arp_bar(S, t_bar, ch, gain=0.60, octave=0)
                pad_chord(S, t_bar, ch, BAR_S * 0.96, gain=0.76)
                if i == 7:
                    snare_roll(S, t_bar + 8 * S16, BEAT * 2.0, 0.28, 0.8, 4)
            elif a == 3:                              # S4 chorus 1
                drum_bar(S, t_bar, "chorus", energy=0.92, crash=(i in (0, 4)), crash_side=1 if i < 4 else -1)
                gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=0.92, chug_dur=0.095)
                bass_bar(S, t_bar, ch, "drive")
                arp_bar(S, t_bar, ch, gain=0.64, octave=0)
                pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.80)
                for st in (0, 12):
                    brass_stab(S, t_bar + st * S16, ch, dur=0.16, gain=0.62, octave=1)
                if i == 7:
                    tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.72)
            elif a == 4:                              # S5 Jeff feature: sparse funky
                drum_bar(S, t_bar, "jeff", energy=0.84, crash=(i in (0, 4)), crash_side=-1 if i < 4 else 1)
                gtr_bar(S, t_bar, ch, "R.x...x.R.x...x.", gain=0.78, chug_dur=0.12, ring=0.40)
                bass_bar(S, t_bar, ch, "jeff")
                arp_bar(S, t_bar, ch, gain=0.52, octave=0, every=2, seq=ARP_SEQ_B)
                pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.76)
                brass_stab(S, t_bar + 14 * S16, ch, dur=0.14, gain=0.38, octave=1)
            elif a == 5:                              # S6 chorus 2
                drum_bar(S, t_bar, "chorus", energy=0.95, crash=(i in (0, 4)), crash_side=1 if i < 4 else -1)
                gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=0.94, chug_dur=0.095)
                bass_bar(S, t_bar, ch, "drive")
                arp_bar(S, t_bar, ch, gain=0.66, octave=0)
                pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.82)
                for st in (0, 12):
                    brass_stab(S, t_bar + st * S16, ch, dur=0.16, gain=0.66, octave=1)
                if i == 7:
                    tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.76)
            elif a == 7:                              # S8 Jeff reprise (bigger but still vocal-led)
                drum_bar(S, t_bar, "chorus", energy=0.94, crash=(i in (0, 4)), crash_side=1 if i < 4 else -1)
                gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=0.94, chug_dur=0.095)
                bass_bar(S, t_bar, ch, "drive")
                arp_bar(S, t_bar, ch, gain=0.62, octave=0)
                pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.84)
                for st in (0, 12):
                    brass_stab(S, t_bar + st * S16, ch, dur=0.17, gain=0.68, octave=1)
                if i == 7:
                    tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.76)
            continue
        if a == 6 and 4 <= i < 7:                    # S7 instrumental break (lead synth) bars 52-54
            drum_bar(S, t_bar, "chorus", energy=0.92, crash=(i == 4), crash_side=-1)
            gtr_bar(S, t_bar, ch, "X.x.X.xxX.x.X.xx", gain=0.90, chug_dur=0.095)
            bass_bar(S, t_bar, ch, "hook")
            arp_bar(S, t_bar, ch, gain=0.45, octave=1, every=2)
            pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.74)
            continue
        if a == 6 and i == 7:                         # bar 55: break turnaround into S8
            drum_bar(S, t_bar, "build", energy=0.95, crash=True)
            gtr_bar(S, t_bar, ch, "X.xxX.xxX.xxX.xx", gain=0.92, chug_dur=0.09)
            bass_bar(S, t_bar, ch, "hook")
            arp_bar(S, t_bar, ch, gain=0.5, octave=1)
            pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.80)
            snare_roll(S, t_bar + 8 * S16, BEAT * 2.0, 0.28, 0.82, 4)
            tom_fill(S, t_bar + 14 * S16, beats=0.5, gain=0.75, hits=4)
            continue
        if a == 8 and i == 6:                         # S9 bar 70 (between the finale hits)
            drum_bar(S, t_bar, "chorus", energy=0.98, crash=False, ghost=True)
            gtr_bar(S, t_bar, ch, "X.xxX.xxX.xxX.xx", gain=0.95)
            bass_bar(S, t_bar, ch, "hook")
            arp_bar(S, t_bar, ch, gain=0.60, octave=0)
            pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.82)
            continue
        if a == 8 and i == 7:                         # bar 71 -> final crash at 148.7857
            pass
        # bars not explicitly drawn above (S9 bar 69 D) fall through to a light groove
        drum_bar(S, t_bar, "build", energy=0.94, crash=False, ghost=True)
        gtr_bar(S, t_bar, ch, "X.xxX.xxX.xxX.xx", gain=0.92)
        bass_bar(S, t_bar, ch, "hook")
        arp_bar(S, t_bar, ch, gain=0.58, octave=0)
        pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.80)

    # S7 break lead melody (bars 52-55 = 8th-note phrases, notes (midi, 8th step, len in 8ths))
    break_t = tb(16 + 4)          # slot 2 (s3) starts at bar 16; break bars 20-23
    lead = [(76, 0, 1), (71, 1, 1), (76, 2, 1), (78, 3, 1), (80, 4, 2), (78, 6, 1), (76, 7, 1),
            (76, 8, 1), (78, 9, 1), (80, 10, 1), (83, 11, 1), (80, 12, 2), (78, 14, 1), (76, 15, 1),
            (74, 16, 1), (78, 17, 1), (81, 18, 1), (78, 19, 1), (74, 20, 2), (78, 22, 1), (81, 23, 1),
            (71, 24, 1), (75, 25, 1), (78, 26, 1), (83, 27, 1), (78, 28, 2), (75, 30, 1), (80, 31, 1)]
    for mnote, st, ln in lead:
        lead_note(S, break_t + st * (BEAT / 2), mnote, ln * (BEAT / 2) * 0.88, gain=1.0)

    # ---------------- vocal placements (revision-4: Jeff = SoulX, hero lines = SUIT robot voice)
    if not no_vox:
        # GO! hooks (Jeff): slot 3 (s4 hero transformation = old S1) bars 24,26,28,30; slot 8 (s9 finale) bars 64,66,68
        for bar in (24, 26, 28, 30, 64, 66, 68):
            V.go(S, tb(bar) - 0.006, "go3", gain=1.0)
        V.go(S, tb(30) + 1.30, "go1", gain=0.95, echo=True)             # "... — GO!" on the 4th s4 card
        # s9 finale card 3 (rev 6): "GO! GO! GO!" (go3 above, bar 68) then Jeff shouts "Die you idol!" at bar 68+1.55
        y = SV.get("die_idol")                                  # rev 7: the SUIT robot voice says it
        if y is None:
            print("  WARNING missing suit_song die_idol")
        else:
            t0 = tb(68) + DIE_IDOL_AT
            S.add("vocals", t0, y, gain=1.10)
            for edt, eg, pan in ((0.29, 0.26, -0.45), (0.58, 0.10, 0.45)):
                S.add("vocals", t0 + edt, y, gain=1.10 * eg, pan=pan)
        for src, name, beat, eg in ((V, "off_stage", OFF_STAGE_AT, 0.20), (SV, "my_ass", MY_ASS_AT, 0.10)):
            y = src.get(name)
            if y is None:
                print("  WARNING missing", name); continue
            t0 = tb(64, beat)
            S.add("vocals", t0, y, gain=1.12)
            S.add("vocals", t0 + 0.27, y, gain=1.12 * eg, pan=-0.4)
        # s3 Giant Robot Jeff tower taunts (slot 2, bars 16, 18, 20, 22; Jeff)
        for k, bar in enumerate((16, 18, 20, 22)):
            y = V.get("ts3_%d" % (k + 1))
            if y is None:
                print("  WARNING missing vox ts3_%d" % (k + 1)); continue
            S.add("vocals", tb(bar) - 0.004, y, gain=1.04)
            for dt, g, pan in ((0.27, 0.15, -0.42), (0.54, 0.06, 0.42)):  # tower echo
                S.add("vocals", tb(bar) + dt, y, gain=g, pan=pan)
        # Jeff sung lines (slots 0, 1; SoulX)
        for (s, half), vid in LINES.items():
            y = V.get(vid)
            if y is None:
                print("  WARNING missing vox", vid); continue
            S.add("vocals", sec_t(s, half) - 0.004, y, gain=1.0)
            if s == 1:                    # reprise / robot-growing slot: a little echo halo
                for dt, g, pan in ((0.26, 0.16, -0.4), (0.52, 0.07, 0.4)):
                    S.add("vocals", sec_t(s, half) + dt, y, gain=g, pan=pan)
        # HERO sung lines (s5, 4-line s6, s7, 4-line s8; SUIT robot voice, one per 2-bar slot, light arena echo halo)
        for bar, sid, _txt, _d in HERO_LINES:
            y = SV.get(sid)
            if y is None:
                print("  WARNING missing suit_song", sid); continue
            t0 = tb(bar) - 0.004
            S.add("vocals", t0, y, gain=1.0)
            for dt, g, pan in ((0.29, 0.18, -0.42), (0.58, 0.07, 0.42)):
                S.add("vocals", t0 + dt, y, gain=g, pan=pan)

    # ---------------- final crash on bar 71 downbeat (148.7857) + ring-out to 150.5714
    tf = tb(71)
    crash_at(S, tf, gain=1.15, pan=0.0)
    S.add("kick", tf, K["kick"], gain=0.95)
    S.add("snare", tf, K["snare"], gain=0.75)
    gtr_hit(S, tf, 1.15, "E", accent=1.05, decay=0.5, sus=0.4, rel=0.10, gain=1.05)
    brass_stab(S, tf, "E", dur=0.45, gain=0.85, octave=1)
    S.add("bass", tf, bass_note(CH["E"]["bass"], 1.10, 1.05))
    pad_chord(S, tf, "E", 1.25, gain=0.95, extra_octave=True, r=0.20)
    print("  final crash at", round(tf, 4), "-> end", round(N / SR, 4))

    mix = S.mixdown()[:, :N]
    vox = S.vox_raw[:, :N]
    music = mix - vox
    # ---- automatic vocal/bed balance over the sung lines (song part only)
    hop = 2205; nfr = N // hop
    ev = np.sqrt(np.array([np.mean(vox[:, k * hop:(k + 1) * hop] ** 2) for k in range(nfr)]))
    em = np.sqrt(np.array([np.mean(music[:, k * hop:(k + 1) * hop] ** 2) for k in range(nfr)]))
    tfr = (np.arange(nfr) + 0.5) * hop / SR
    act = (tfr > 22.5) & (ev > 0.06 * ev[tfr > 22.5].max())
    vox_rms = float(np.sqrt(np.mean(ev[act] ** 2))); mus_rms = float(np.sqrt(np.mean(em[act] ** 2)))
    g = 10 ** (TARGET_BALANCE_DB / 20.0) * mus_rms / (vox_rms + 1e-12) if vox_rms > 1e-6 else 0.0
    final = music + g * vox
    print("  balance: vox %.4f bed %.4f (%.1f dB) -> vox gain %.3f; after: vox/bed %+.1f dB" % (
        vox_rms, mus_rms, 20 * np.log10(vox_rms / mus_rms), g, 20 * np.log10(vox_rms * g / mus_rms)))
    # Act 1 line vs bed
    a0, a1 = secs(14.6), secs(19.6)
    vr = np.sqrt(np.mean((g * vox[:, a0:a1]) ** 2)); mr = np.sqrt(np.mean(music[:, a0:a1] ** 2))
    print("  act1 line: vox %.4f bed %.4f -> vox/bed %+.1f dB" % (vr, mr, 20 * np.log10(vr / (mr + 1e-12))))
    hs = secs(1.5); he = secs(9.0)
    print("  act1 rumble 1.5-9.0 rms %.1f dBFS (pre-master)" % (20 * np.log10(np.sqrt(np.mean(final[:, hs:he] ** 2)) + 1e-12)))
    final = master(final, target_rms_db=-19.0, peak_ceiling=0.80, hshelf_db=7.0, mud_cut=0.22, knee_frac=0.62)
    # edges: tiny fade in / longer fade out on the tail
    fi = secs(0.02); final[:, :fi] *= np.linspace(0, 1, fi)
    fo = secs(0.10); final[:, -fo:] *= np.linspace(1, 0, fo) ** 1.4
    assert final.shape == (2, N)
    return final


def intro_captions():
    r = lambda t: round(t, 3)
    bar = lambda b, beat=0.0: T0 + b * BAR_S + beat * BEAT
    sec = lambda s, half=0: sec_t(s, half)
    add = lambda t, d, text, who="jeff": caps.append({"t": r(t), "d": round(d, 3), "text": text, "who": who})
    caps = []
    # Act 1 (rev5 lyric)
    add(14.6, 5.6, "I'm not dead mother fucker. I'm gayest of all!")
    # s1 (slot 0, old S5): Jeff on stage
    add(sec(0, 0), 5.9, "Jeff is gay, so gay — I'm the king of the show!")
    add(sec(0, 1), 5.9, "Gayness trumps all, I'm a fucking fag!")
    # s2 (slot 1, old S8): grows into Giant Robot Jeff
    add(sec(1, 0), 5.9, "Gayness is the best trait of all!")
    add(sec(1, 1), 5.9, "I am the Fag, and I'm ten feet tall!")
    # s3 (slot 2, old S7 groove+break): 4 tower taunts, one per 4 bars (Jeff)
    for k in range(4):
        add(bar(16 + 2 * k), 3.4, TOWER_TEXT[k])
    # s4 (slot 3, old S1): HERO TRANSFORMATION, 4 GO cards (Jeff voice)
    add(bar(24), 3.4, "GO! GO! GO!")
    add(bar(26), 3.4, "GO! GO! GO!")
    add(bar(28), 3.4, "GO! GO! GO!")
    add(bar(30), 3.5, "GO! GO! GO! — GO!")
    # s5..s8: HERO lines, SUIT robot voice (s6/s8 = 4-line choruses, one caption per 2-bar HERO_LINES slot)
    for b, _sid, txt, d in HERO_LINES:
        add(bar(b), d, txt, who="suit")
    # s9 (slot 8, old finale): 2 Jeff GO cards + hero catchphrase card
    add(bar(64), 3.45, "GO! GO! GO!")
    add(bar(66), 3.45, "GO! GO! GO!")
    add(bar(68), 3.1, "GO! GO! GO! Die you idol!", who="suit")
    add(bar(64, OFF_STAGE_AT), 2.0, "Get off my stage, bitch!")
    add(bar(64, MY_ASS_AT), 1.3, "Ow! My ass!", who="suit")
    return caps


def intro_marks():
    bar = lambda b: T0 + b * BAR_S
    return {"rise_start": 1.5, "rise_end": 8.8, "lights_on": 9.2, "getup": 11.6, "sing_line": 14.6, "sing_end": 20.4,
            "fog": 20.6, "drop": 22.0, "s1": bar(0), "s2": bar(8), "s3": bar(16), "s4": bar(24), "s5": bar(32),
            "s6": bar(40), "s7": bar(48), "s8": bar(56), "s9": bar(64), "end": 150.5714}


# ------------------------------------------------------------------ FIGHT LOOP (16 bars, thin background bed)
LOOP_CH = ["E", "B", "C#m", "A", "E", "B", "C#m", "A",
           "C#m", "A", "E", "B", "E", "D", "A", "B"]


def build_loop():
    N = LOOP_N
    S = Song(N, tail_s=0.0, wrap=True)
    tb = lambda bar, beat=0.0: bar * BAR_S + beat * BEAT
    K = kit()
    for bar in range(16):
        t_bar = tb(bar); ch = LOOP_CH[bar]; sec = bar // 4; i = bar % 4
        if sec == 0:                                   # light groove A
            drum_bar(S, t_bar, "verse", energy=0.9, crash=(i == 0), ghost=True)
            gtr_bar(S, t_bar, ch, "X.x.X.x.X.x.X.x.", gain=0.9, chug_dur=0.11)
            bass_bar(S, t_bar, ch, "8ths")
            arp_bar(S, t_bar, ch, gain=0.62, octave=0, every=2)
            pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.78)
            if i == 3: tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.72)
        elif sec == 1:                                 # groove B: a little movement (arp 16ths, hook bass)
            drum_bar(S, t_bar, "chorus", energy=0.9, crash=(i in (0, 2)), crash_side=1 if i % 2 == 0 else -1)
            gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=0.9, chug_dur=0.095)
            bass_bar(S, t_bar, ch, "jeff")
            arp_bar(S, t_bar, ch, gain=0.62, octave=0)
            pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.80)
            for st in (0, 12):
                brass_stab(S, t_bar + st * S16, ch, dur=0.16, gain=0.55, octave=1)
            if i == 3: tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.75)
        elif sec == 2:                                 # C#m A E B: half-time-feel verse, then build
            if i < 2:
                drum_bar(S, t_bar, "verse", energy=0.88, crash=(i == 0), ghost=True)
                gtr_bar(S, t_bar, ch, "X.x.X.x.X.x.X.x.", gain=0.88, chug_dur=0.11)
                bass_bar(S, t_bar, ch, "8ths")
                arp_bar(S, t_bar, ch, gain=0.55, octave=0, every=2)
                pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.76)
            else:
                drum_bar(S, t_bar, "build", energy=0.9, crash=(i == 2))
                gtr_bar(S, t_bar, ch, "X.xxX.x.X.xxX.x.", gain=0.9, chug_dur=0.095)
                bass_bar(S, t_bar, ch, "drive")
                arp_bar(S, t_bar, ch, gain=0.62, octave=0)
                pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.80)
                if i == 3:
                    snare_roll(S, t_bar + 8 * S16, BEAT * 2.0, 0.26, 0.8, 4)
        else:                                          # E D A B: final build bar 15 with roll + fill + riser into wrap
            if i < 3:
                drum_bar(S, t_bar, "chorus", energy=0.94, crash=(i in (0, 2)), crash_side=1 if i % 2 == 0 else -1)
                gtr_bar(S, t_bar, ch, "X.xxX.xxX.xxX.xx", gain=0.94, chug_dur=0.095)
                bass_bar(S, t_bar, ch, "hook")
                arp_bar(S, t_bar, ch, gain=0.64, octave=0)
                pad_chord(S, t_bar, ch, BAR_S * 0.95, gain=0.82)
                for st in (0, 12):
                    brass_stab(S, t_bar + st * S16, ch, dur=0.16, gain=0.56, octave=1)
                if i == 2: tom_fill(S, t_bar + 12 * S16, beats=1.0, gain=0.75)
            else:
                drum_bar(S, t_bar, "build", energy=0.95, crash=False)
                for st in range(0, 16, 2):
                    S.add("hats", t_bar + st * S16 + S16, K["hat"], gain=0.34, pan=0.22)
                gtr_bar(S, t_bar, ch, "XxxxXxxxXxxxXxxx", gain=0.95)
                bass_bar(S, t_bar, ch, "hook")
                arp_bar(S, t_bar, ch, gain=0.64, octave=1, ramp=0.4)
                pad_chord(S, t_bar, ch, BAR_S * 0.98, gain=0.84)
                snare_roll(S, t_bar + 8 * S16, BEAT * 2.0, 0.30, 0.85, 4)
                snare_roll(S, t_bar + 14 * S16, BEAT * 0.5, 0.5, 0.9, 8)
                tom_fill(S, t_bar + 15 * S16, beats=0.25, gain=0.75, hits=3)
    S.add("fx", tb(14), riser(2.0 * BAR_S, 280, 7000, 0.32), gain=1.0)
    S.add("crash", 0.0, K["crash"], gain=0.7, pan=0.0)
    mix = S.mixdown()
    assert mix.shape == (2, N)
    mix = master(mix, target_rms_db=-21.4, peak_ceiling=0.65, hshelf_db=6.0, mud_cut=0.22, knee_frac=0.62)
    return mix


# ------------------------------------------------------------------ output
def write_ogg(song, path, q=5, max_peak=None):
    """Encode stereo OGG Vorbis; decode and trim gain until the DECODED peak is under max_peak."""
    with tempfile.TemporaryDirectory() as d:
        wv = os.path.join(d, "x.wav")
        x = np.ascontiguousarray(song.T).copy()
        for it in range(6):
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


def audio_stats(x, label):
    rms_ch = 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
    print("%s: shape %s, %.6f s, peak %.3f, rms/ch %.2f dB" % (label, x.shape, x.shape[1] / SR, float(np.abs(x).max()), rms_ch))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=os.path.join(TMP, "pillar_work"))
    ap.add_argument("--soulx3", default=None)
    ap.add_argument("--soulx2", default=None)
    ap.add_argument("--soulx1", default=os.path.join(TMP, "pillar_soulx", "out"))
    ap.add_argument("--only", default="")
    ap.add_argument("--no-vox", action="store_true")
    args = ap.parse_args()
    s3 = args.soulx3 or os.path.join(args.work, "soulx3", "out")
    s2 = args.soulx2 or os.path.join(args.work, "soulx2", "out")
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(args.work, exist_ok=True)
    if args.only in ("", "loop"):
        loop = build_loop()
        audio_stats(loop, "loop")
        assert loop.shape == (2, LOOP_N) and np.abs(loop).max() <= 0.6501
        seam = float(np.abs(loop[:, 0] - loop[:, -1]).max())
        typical = float(np.percentile(np.abs(np.diff(loop, axis=1)), 99.9))
        print("  loop seam step %.4f vs p99.9 sample step %.4f" % (seam, typical))
        write_ogg(loop, os.path.join(OUT, "pillar_fight_loop.ogg"), q=5, max_peak=0.70)
    if args.only in ("", "intro"):
        intro = build_intro(args.work, s3, s2, args.soulx1, args.no_vox)
        audio_stats(intro, "intro")
        assert intro.shape == (2, N_INTRO) and np.abs(intro).max() <= 0.8001
        write_ogg(intro, os.path.join(OUT, "pillar_intro.ogg"), q=5, max_peak=0.855)
        caps = intro_captions()
        json.dump(caps, open(os.path.join(args.work, "intro_captions.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        json.dump(intro_marks(), open(os.path.join(args.work, "intro_marks.json"), "w", encoding="utf-8"), indent=1)
        print("  captions:", len(caps), "marks:", intro_marks())


if __name__ == "__main__":
    main()

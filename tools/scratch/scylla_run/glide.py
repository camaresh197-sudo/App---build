"""Scratch: portamento for Scylla's Band singing. The runtime feeds the flow a step-wise melody (one flat pitch per note,
singing.frame_melody); this patch replaces each step between two touching notes with a raised-cosine slide, so the
voice glides from word to word. GLIDE = total slide time in seconds (0 = the runtime's own steps); the slide starts
LEAD of the way before the boundary and is capped at CAP of either note's length.
Use: import glide; glide.install(0.16) before rt.sing(...)."""
import numpy as np
from scyllasband import singing

_ORIG = singing.frame_melody
GLIDE, LEAD, CAP = 0.16, 0.6, 0.45
# expression (Wren v33, "too little expression"): delayed vibrato on held notes, a scoop up into a note after a rest,
# a fall-off at the end of a line. 0 turns each off.
VIB, VIB_HZ, VIB_DELAY, VIB_MIN = 0.0, 5.5, 0.18, 0.3   # depth (semitones, peak), rate, onset delay (s), shortest note
SCOOP, SCOOP_S = 0.0, 0.09                               # semitones below, seconds to reach the note
FALL, FALL_S = 0.0, 0.16                                 # semitones down, seconds at the end of the line's last note


def frame_melody(notes, frames, *, hop=singing.HOP, sample_rate=singing.SAMPLE_RATE,
                 midi_center=singing.MIDI_CENTER, midi_scale=singing.MIDI_SCALE):
    out = _ORIG(notes, frames, hop=hop, sample_rate=sample_rate, midi_center=midi_center, midi_scale=midi_scale)
    centres = (np.arange(int(frames), dtype=np.float64) * hop + hop // 2) / sample_rate
    pitched = [n for n in notes if n.midi is not None and n.end > n.start]
    hopt = hop / sample_rate
    for k, n in enumerate(pitched):
        w = (centres >= n.start) & (centres < n.end)
        if not w.any():
            continue
        tt = centres[w] - n.start
        dev = np.zeros(tt.size)
        if VIB > 0 and n.end - n.start >= VIB_MIN:
            ramp = np.clip((tt - VIB_DELAY) / 0.15, 0, 1)
            dev += VIB * ramp * np.sin(2 * np.pi * VIB_HZ * np.maximum(tt - VIB_DELAY, 0))
        after_rest = k == 0 or abs(n.start - pitched[k - 1].end) > hopt
        if SCOOP > 0 and after_rest:
            dev -= SCOOP * np.clip(1 - tt / SCOOP_S, 0, 1) ** 2
        line_end = k == len(pitched) - 1 or abs(pitched[k + 1].start - n.end) > hopt
        if FALL > 0 and line_end:
            dev -= FALL * np.clip((tt - (n.end - n.start - FALL_S)) / FALL_S, 0, 1) ** 2
        out[w, 0] += dev / midi_scale
    if GLIDE <= 0:
        return out
    for a, b in zip(pitched, pitched[1:]):
        if abs(b.start - a.end) > hop / sample_rate or a.midi == b.midi:
            continue  # a rest in between, or no pitch change: nothing to slide
        pre = min(GLIDE * LEAD, CAP * (a.end - a.start))
        post = min(GLIDE * (1 - LEAD), CAP * (b.end - b.start))
        t0, t1 = a.end - pre, a.end + post
        win = (centres >= t0) & (centres < t1)
        if not win.any():
            continue
        x = (centres[win] - t0) / (t1 - t0)
        w = 0.5 - 0.5 * np.cos(np.pi * x)
        base = np.where(centres[win] < a.end, a.midi, b.midi)
        out[win, 0] += ((a.midi + (b.midi - a.midi) * w) - base) / midi_scale   # keep any vibrato already added
    return out


def install(glide=0.16, lead=0.6, vib=0.0, scoop=0.0, fall=0.0):
    global GLIDE, LEAD, VIB, SCOOP, FALL
    GLIDE, LEAD, VIB, SCOOP, FALL = glide, lead, vib, scoop, fall
    singing.frame_melody = frame_melody

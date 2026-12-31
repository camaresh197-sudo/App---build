"""Jeff Neutral B (Rainbow Wrist Beam) sound: a bright prism zap + rising chime.

Synthesised with the shared helpers in build_autori_audio.py; writes rainbow_beam.ogg and
rainbow_beam_2.ogg to godot/hula/audio/fight/ (Jeff's move sfx, level.gd `rainbow_beam`).
Run: python tools/jake_fight/build_jeff_beam_audio.py [--out DIR]
"""
import argparse
import os
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_autori_audio as ba

REPO = ba.REPO
SR = ba.SR


def beam(seed: int, blip: float = 0.0):
    ba.R = np.random.default_rng(seed)
    T, noise, filt, sweep, env, hump = ba.T, ba.noise, ba.filt, ba.sweep, ba.env, ba.hump
    # laser zap: quick noise crack, rising prism sweep, moving airy band
    parts = [
        (filt(noise(.05), 2200, 12000) * env(.05, .0008, .012) * .55, 0.0),
        (sweep(220, 70, .16, .45) * env(.16, .002, .055) * .55, 0.0),
        (sweep(520 + blip, 1760 + blip, .30, .75) * hump(.30, .16, 1.3) * .34, 0.012),
        (ba.movingband(.38, 1100, 6800, .75) * hump(.38, .18, 1.5) * .48, 0.0),
        (ba.movingband(.34, 4200, 9500, .95) * hump(.34, .35, 1.3) * .15, 0.06),
    ]
    # rainbow arpeggio: bright bell-like chimes climbing a D major stack
    for i, f in enumerate([587.33, 739.99, 880.0, 1174.66, 1479.98, 1760.0]):
        parts.append((ba.bell(f, .30, .085) * (.19 - i * .012), .035 + i * .032 + blip * .0005))
    parts += [
        (ba.bell(2349.3, .30, .075) * .13, .21),
        (ba.bell(2959.96, .26, .065) * .10, .27),
        (ba.sweep(1800, 3600, .18) * env(.18, .05, .05) * .09, .15),
    ]
    y = ba.mix(*parts)
    y = ba.room(y, .36, .15)
    return ba.cut(np.asarray(y, dtype=np.float64))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "godot", "hula", "audio", "fight"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for name, seed, blip in [("rainbow_beam", 31, 0.0), ("rainbow_beam_2", 47, 36.0)]:
        x = beam(seed, blip)
        x = x / (np.abs(x).max() + 1e-9) * .88
        p = os.path.join(a.out, name + ".ogg")
        sf.write(p, x.astype(np.float32), SR, format="OGG", subtype="VORBIS")
        rms = 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
        print("%s: %.2fs rms %.0fdB %dKB" % (name, len(x) / SR, rms, os.path.getsize(p) // 1024))


if __name__ == "__main__":
    main()

"""Real recorded crowd reaction for the anthem intro ("Donald J. Trump!" is introduced): a combined cheer + boo bed.

Sources (both CC0 1.0, Freesound PD/CC0 preview MP3s, 48 kHz stereo):
  - cheers: freesound 829453 "CRWDReac SOCCER Millerntor Stadium Crowd Reaction Excited 01" by itmightgetloud
    (https://freesound.org/people/itmightgetloud/sounds/829453/), live 29,546-fan stadium roar, cut 33.60-43.60 s
  - booing: freesound 264378 "crowd booing" by HowardV (https://freesound.org/people/HowardV/sounds/264378/),
    ~20 adults loudly booing, cut 0.00-10.00 s, 90 Hz high-pass, level -4 dB below the cheer RMS.
The first version was synthesized (vowel voices + filtered noise + claps) and sounded like static/hiss; this uses
the real recordings instead. Volume automation for the intro (announce.wav is 10.57 s, 2026-12-18 "Donald J. Trump"):
quiet murmur (0.16) until the announcer says "Donald J. Trump!" at ~4.13-6.37 s into announce.wav, swell
4.10-4.75 s, hold, fade out 9.55-10.45 s before the song (starts at 10.57 s).

Usage: python tools/trump_anthem/gen_crowd.py [source_dir]
  source_dir defaults to <temp>/opencode/crowd_src (downloaded CC0 source mp3s; not committed).
Writes <temp>/opencode/anthem_voice/cheerboo.wav and godot/hula/audio/anthem/cheerboo.ogg.
"""
import os, sys, subprocess, numpy as np, soundfile as sf, scipy.signal as ss

T = os.path.join(os.environ["TEMP"], "opencode")
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(T, "crowd_src")
OUT_OGG = os.path.join(REPO, "godot", "hula", "audio", "anthem", "cheerboo.ogg")
SR = 48000
DUR = 10.55
DUR_MP3 = 10.6
CHEER_MP3 = "freesound_829453_itmightgetloud_CRWDReac_SOCCER_Millerntor_Stadium_Crowd_Reaction_Excited_01_PHILIPP_F_hq.mp3"
BOO_MP3 = "freesound_264378_HowardV_crowd_booing_by_HowardV_hq.mp3"


def load_mp3(name, start, dur):
    p = os.path.join(SRC, name)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(dur), "-i", p,
                          "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    y = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)
    return y[: int(round(dur * SR))]


def smoothstep(a, b, x):
    u = np.clip((x - a) / max(1e-6, b - a), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def main():
    cheer = load_mp3(CHEER_MP3, 33.60, DUR_MP3)    # stadium roar, 10.6 s
    boo = load_mp3(BOO_MP3, 0.0, DUR_MP3)          # group booing, 10.6 s
    n = int(round(DUR * SR))
    cheer = cheer[:n].copy(); boo = boo[:n].copy()
    # high-pass the boo at 90 Hz, set it 4 dB below the cheer RMS
    sos = ss.butter(2, 90.0, "highpass", fs=SR, output="sos")
    boo = ss.sosfilt(sos, boo, axis=0)
    rc = float(np.sqrt(np.mean(cheer ** 2))); rb = float(np.sqrt(np.mean(boo ** 2)) + 1e-12)
    boo *= (rc * 10 ** (-4.0 / 20.0)) / rb
    mix = cheer + boo
    # intro envelope: quiet murmur -> swell on "Donald J. Trump!" (10.57 s announce timeline)
    t = np.arange(n) / SR
    env = (0.16 + 0.84 * smoothstep(4.10, 4.75, t)) * (1.0 - smoothstep(9.55, 10.45, t))
    fi = int(0.04 * SR); env[:fi] *= np.linspace(0.0, 1.0, fi)
    mix *= env[:, None]
    # gentle master: peak 0.60, a touch of soft knee so the loudest cheer peaks stay round
    pk = 0.60
    mix *= pk / float(np.abs(mix).max())
    fo = int(0.08 * SR); mix[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None]
    hold = mix[int(4.9 * SR):int(9.5 * SR)]
    print("cheerboo: dur", round(n / SR, 2), "s peak", round(float(np.abs(mix).max()), 3),
          "hold rms", round(float(np.sqrt(np.mean(hold ** 2))), 4),
          "murmer rms", round(float(np.sqrt(np.mean(mix[int(0.3 * SR):int(3.8 * SR)] ** 2))), 4))
    V = os.path.join(T, "anthem_voice"); os.makedirs(V, exist_ok=True)
    wav = os.path.join(V, "cheerboo.wav")
    sf.write(wav, mix.astype(np.float32), SR, subtype="PCM_16")
    os.makedirs(os.path.dirname(OUT_OGG), exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", wav, "-c:a", "libvorbis", "-q:a", "5", OUT_OGG], check=True)
    print("wrote", OUT_OGG, os.path.getsize(OUT_OGG), "bytes")


if __name__ == "__main__":
    main()

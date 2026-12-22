"""Pillar outro (heart rip + Jeff's death ballad) and the two extra fight layers -> godot/hula/audio/pillar/*.ogg,
godot/hula/data/data_pillar_outro.json (marks, captions, mouth tracks). Usage: python3 build_outro.py WORK
WORK/soulx9/out = Jeff (soulx_meta9.py + soulx_run.py), WORK/suit_song = the suit (build_vox_piper.py --suit-song --ids=out_take,out_over,out_park)."""
import json, os, sys
import numpy as np, soundfile as sf
from scipy.signal import fftconvolve
import build_songs as B
from synthlib import *
W2 = BAR * 2.0                       # one half-time bar, 3.5714 s
T_GRAB, T_RIP, T_BEAT = 1.65, 2.85, 5.00
T_SONG = T_BEAT + W2                 # one bar of his heart alone, loud, before he sings
bar = lambda k, q=0.0: T_SONG + k * W2 + q * BEAT * 2.0      # q = half-time beat 0..4
T_SQUEEZE = bar(7, 3.1); T_POP = bar(8, 0.0); T_FALL = T_POP + 0.25
T_OVER, T_ENC, T_DROP, T_PARK, T_END = T_POP + 2.1, T_POP + 3.9, T_POP + 5.0, T_POP + 6.1, T_POP + 9.0
LINES = [("o1", 0, "My heart! My big gay beating heart!"), ("o2", 1, "I was a legend! I was a work of art!"), ("o3", 2, "Dim the lights and play my song,"),
         ("o4", 3, "bury me in my sparkly thong!"), ("o5", 4, "Tell Patrick he can't have my shoes!"), ("o6", 5, "So cold... so gay..."), ("o7", 6, "Gayness... never... DIES!")]
CHD = [("C#m", "A"), ("E", "B"), ("C#m", "A"), ("A", "B"), ("A", "B"), ("C#m", None), ("A", "B"), ("E", "E")]
rng = np.random.default_rng(5)

def piano(m, dur, g=1.0):
    n = secs(dur + 0.6); t = np.arange(n) / SR; f = midi(m); y = np.zeros(n)
    for k in range(1, 9):
        fk = f * k * np.sqrt(1 + 0.0004 * k * k)
        if fk > 12000: break
        y += np.sin(2 * np.pi * fk * t + k) * (0.75 ** (k - 1)) / k * np.exp(-t * (1.1 + 0.55 * k) * (f / 300) ** 0.35)
    y += 0.05 * rng.standard_normal(n) * np.exp(-t * 90)
    r = np.clip((dur + 0.6 - t) / 0.5, 0, 1); a = np.clip(t / 0.003, 0, 1)
    return y * r * a * g * 0.8

def boom(f0=90, f1=36, d=0.5, g=1.0):
    n = secs(d); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t * 18)
    return np.tanh(2.0 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)) * g
# his heart beats the hook of the victory song, "I am Jeff and I'm so gay": seven even beats and a rest = one half-time bar, on the hook's own notes
HOOK = [(0, .75), (4, .75), (7, 1.0), (0, .7), (2, .8), (-1, .8), (-5, 1.1)]      # (semitones from the first word, accent): G B D G A F# D
def heartbeat():
    """[lub, dub] from a real recording (heartbeat_cc0.flac, CREDITS.md), with overtones so a phone speaker can play it"""
    y, sr = sf.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "heartbeat_cc0.flac"))
    y = np.asarray(y, float); y = y.mean(1) if y.ndim > 1 else y
    y = np.interp(np.arange(int(len(y) * SR / sr)) * sr / SR, np.arange(len(y)), y); out = []
    for a, b in ((.17, .43), (.51, .80)):
        z = y[secs(a):secs(b)].copy(); f = secs(.012); z[:f] *= np.linspace(0, 1, f); f = secs(.09); z[-f:] *= np.linspace(1, 0, f); z /= np.abs(z).max()
        z = z + .55 * bp(np.tanh(5 * z), 130, 520, 2); out.append(z / np.abs(z).max())
    return out
def heart_track(n):
    """loud once (the bar before the song), then quiet and in time until the fist closes"""
    y = np.zeros(n); lub, dub = heartbeat()
    for b in range(-1, 8):
        for k, (st, ac) in enumerate(HOOK):
            t = bar(b) + k * W2 / 8; r = 2 ** ((st - 1) / 12)
            for z, dt, g in ((lub, 0, 1.0), (dub, .17, .5)):
                z = np.interp(np.arange(int(len(z) / r)) * r, np.arange(len(z)), z); s = secs(t + dt)
                y[s:s + len(z)] += z * g * ac * (1.0 if b < 0 else (.36, .36, .42, .50, .50, .42, .50, .50)[b])
    return np.stack([y, y])
def squelch(d, g=1.0, lo=180, hi=900, n=9):      # wet: bubbles over a smear of low noise
    N = secs(d); y = bp(rng.standard_normal(N), lo, hi, 2) * np.sin(np.pi * np.linspace(0, 1, N)) ** 1.5 * .9
    for _ in range(n):
        m = secs(rng.uniform(.02, .06)); s = rng.integers(0, max(1, N - m)); x = np.arange(m) / m; f = rng.uniform(lo, hi) * (1 + rng.uniform(.4, 1.6) * x)
        y[s:s + m] += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * x) * .7
    return y * g
def noise(d, lo, hi, dec, g=1.0):
    n = secs(d); return bp(rng.standard_normal(n), lo, hi, 2) * np.exp(-np.arange(n) / SR * dec) * g
def choir(S, t, notes, dur, g):
    for i, m in enumerate(notes):
        y = np.zeros(secs(dur + .4) + 2)
        for d in (-7, 5, 11):
            z = note(midi(m), dur, kind="saw", a=0.22, d=.4, s=.85, r=.38, detune=d, max_h=20, vib=.9)[:len(y)]; y[:len(z)] += z
        y = bp(y, 480, 900, 2) + .6 * bp(y, 1000, 1500, 2) + .25 * bp(y, 2500, 3300, 2)
        S.add("pad", t, y, gain=g, pan=(-.6, .6, -.2, .2)[i % 4])

def track(y, sr):                    # lips.py's mouth track
    from scipy.signal import butter, sosfiltfilt
    FPS = 30; lo = sosfiltfilt(butter(4, [180, 1000], "band", fs=sr, output="sos"), y); hi = sosfiltfilt(butter(4, [1400, 3200], "band", fs=sr, output="sos"), y)
    n = int(len(y) / sr * FPS) + 2; h = sr // FPS
    e = lambda x, i: float(np.sqrt(np.mean(x[max(0, i * h - h // 2):i * h + h] ** 2) + 1e-12)) if i * h < len(y) else 1e-6
    A = np.array([e(lo, i) for i in range(n)]); H = np.array([e(hi, i) for i in range(n)])
    q0 = A + .7 * H; q0 /= np.percentile(q0, 92); o = np.clip((q0 - .12) / .75, 0, 1) ** .75
    q = 20 * np.log10(H / A); m = np.median(q[o > .3]) if (o > .3).any() else 0; r = np.clip(.4 - (q - m) / 14, 0, 1); o[0] = o[-1] = 0
    return [round(float(x), 2) for x in o], [round(float(x), 2) for x in np.convolve(r, [.25, .5, .25], "same")]

def outro(W):
    S = Song(secs(T_END), tail_s=0.0); K = B.kit(); caps = []; lips = {"jeff": [], "suit": []}
    P = lambda n, t, m, d, g=1.0, p=0.0: S.add("ballad", t, piano(m, d), gain=.5 * g, pan=p)
    # the rip
    S.add("fx", 0, riser(T_GRAB, 90, 900, .6), gain=.5)
    S.add("fx", T_GRAB, boom(150, 40, .7), gain=2.2); S.add("fx", T_GRAB, noise(.5, 700, 6000, 12), gain=1.6)
    for k in range(4): S.add("fx", T_GRAB + .15 + .26 * k, squelch(.34, 1.0, 160 + 40 * k, 700 + 160 * k), gain=1.1)                  # it does not want to come
    S.add("fx", T_RIP, noise(.9, 400, 9000, 6), gain=2.0); S.add("fx", T_RIP, boom(220, 45, .9), gain=2.0); S.add("crash", T_RIP, K["crash"], gain=.9)
    S.add("fx", T_RIP, squelch(.7, 1.0, 200, 1500, 22), gain=1.8)
    for k in range(8): S.add("fx", T_RIP + .5 + rng.uniform(0, 1.3), squelch(.07, 1.0, 500, 1100, 2), gain=.45, pan=rng.uniform(-.6, .6))      # drips
    # the ballad
    for b in range(8):
        t0 = bar(b); full = b in (3, 4, 6, 7); mid = b >= 2
        for h in range(2):
            ch = CHD[b][h]
            if ch is None: continue
            t = t0 + h * W2 / 2; c = B.CH[ch]; tr = c["triad"]; dur = W2 / 2
            bn = c["bass"] + 12
            P("p", t, bn, dur, 1.1, -.2); P("p", t, bn + 12, dur, .7, -.1)
            for k, m in enumerate([tr[0], tr[1], tr[2], tr[0] + 12, tr[2], tr[1], tr[2], tr[0] + 12][:8]):      # rolling eighths
                P("p", t + k * dur / 8, m + 12 * (b >= 6), dur / 3, (.62 if k % 4 else .8), .25)
            if b >= 1: B.pad_chord(S, t, ch, dur * .98, gain=.9 + .5 * full, extra_octave=full)
            if mid: choir(S, t, c["high"][:3 + full], dur, 1.2 + .9 * full)
            if full:
                B.gtr_hit(S, t, dur * .95, ch, accent=1.0, decay=1.2, sus=.75, rel=.2, gain=1.1)
                S.add("bass", t, B.bass_note(c["bass"], dur * .95), gain=1.0)
        if b in (2, 3, 4, 6, 7):                                     # half-time drums
            S.add("crash", t0, K["crash"], gain=.8 if full else .4)
            for q in (0, 1.5, 2.5) if b != 7 else (0,): S.add("kick", bar(b, q), d_kick(1.0, .34), gain=1.0)
            for q in (1, 3) if b != 7 else (): S.add("snare", bar(b, q), d_snare(.30, 1.0), gain=1.0)
            for q in range(8) if b != 7 else (): S.add("hats", bar(b, q * .5), d_hat(False), gain=.4, pan=.25)
            if b in (2, 6): B.tom_fill(S, bar(b, 3.0), beats=2.0, gain=1.0, hits=8)
    # bar 5 stands still: only his heart
    S.add("fx", bar(5, 2), riser(W2 / 2, 250, 6000, .4), gain=.7)
    # lead guitar answers
    for b, seq in ((3, ((3.3, 71, .5), (3.65, 73, .5))), (4, ((3.4, 76, .3), (3.7, 78, .35))), (7, ((1.0, 80, .9), (2.0, 83, .9)))):
        for q, m, d in seq: B.lead_note(S, bar(b, q), m, d, gain=.9)
    S.add("fx", bar(7, 1.6), riser(T_POP - bar(7, 1.6), 200, 8000, .7), gain=1.1)
    # squeeze, pop, silence, gags
    for k in range(10): S.add("fx", T_SQUEEZE + .06 * k, squelch(.16, 1.0, 220 + 40 * k, 900 + 120 * k, 5), gain=.9)
    S.add("fx", T_POP, boom(260, 38, 1.1), gain=2.6); S.add("fx", T_POP, noise(1.2, 1500, 13000, 5), gain=1.8); S.add("crash", T_POP, K["crash"], gain=1.2)
    for k in range(26):                                              # glitter
        m = 88 + int(rng.choice([0, 3, 7, 10, 12, 15])); S.add("fx", T_POP + .1 + 1.7 * rng.random() ** 1.5, piano(m, .15), gain=.22, pan=rng.uniform(-.9, .9))
    S.add("fx", T_FALL + .85, boom(110, 30, .7), gain=2.4); S.add("fx", T_FALL + .85, noise(.4, 150, 1800, 12), gain=1.6)
    S.add("fx", T_DROP + .25, boom(110, 34, .5), gain=1.9); S.add("fx", T_DROP + .25, noise(.3, 200, 2400, 14), gain=1.2)
    for k, m in enumerate((61, 60, 59)): P("p", T_OVER - .1 + 0, m - 12, 1.2, .0)
    c = B.CH["E"]
    for k, (q, ms) in enumerate(((0, (52, 59, 64, 68)), (.45, (57, 61, 64, 69)), (.9, (59, 63, 66, 71)), (1.35, (64, 68, 71, 76)))):      # ta-da
        for m in ms: P("p", T_END - 2.35 + q * .75, m, 1.2 if k == 3 else .3, 1.0)
        if k == 3: S.add("crash", T_END - 2.35 + q * .75, K["crash"], gain=.7); S.add("kick", T_END - 2.35 + q * .75, d_kick(1.0, .34))
    # voices
    ir_n = secs(1.6); ir = np.stack([rng.standard_normal(ir_n), rng.standard_normal(ir_n)]) * np.exp(-np.arange(ir_n) / SR * 4.2); ir = hp(ir, 350); ir /= np.sqrt((ir ** 2).sum(1))[:, None]
    def vox(who, name, t, text, wet, d=None):
        p = os.path.join(W, "soulx9/out" if who == "jeff" else "suit_song", name + ".wav")
        y = B.level_vox(B.load_mono(p), rms_db=-14.0); t1 = t - (.12 if who == "jeff" else 0)
        S.add("vocals", t1, y)
        if wet: S.add("vocals", t1, np.stack([fftconvolve(y, ir[0]), fftconvolve(y, ir[1])]) * wet)
        o, r = track(y, SR); lips[who].append({"id": name, "t": round(t1, 3), "o": o, "r": r})
        caps.append({"t": round(t, 3), "d": round(d or len(y) / SR + .3, 2), "text": text, "who": who})
    vox("suit", "out_take", T_RIP + .55, "I'LL BE TAKING THIS!", .12)
    for n, b, tx in LINES: vox("jeff", n, bar(b), tx, .34 if b < 5 else .5, W2 - .15 if b != 6 else W2 * 1.9)
    vox("suit", "out_over", T_OVER, "SHOW'S OVER.", .15); vox("jeff", "o8", T_ENC, "...Encore?", .1); vox("suit", "out_park", T_PARK, "HUH... SO WHERE DO I PUT THIS THING?", .1)
    pn = S.buses.pop("ballad"); mix = S.mixdown()
    n = mix.shape[1]; pn = pn[:, :n] * .55; wet = np.stack([fftconvolve(pn[0], ir[0])[:n], fftconvolve(pn[1], ir[1])[:n]]) * .22
    bed = mix - S.vox_raw + pn + wet
    v = S.vox_raw; act = np.abs(v).max(0) > .02
    rb = np.sqrt(np.mean(bed[:, act] ** 2)); rv = np.sqrt(np.mean(v[:, act] ** 2)); bed *= min(1.0, rv / rb * 10 ** (-5.0 / 20)); print("bed trimmed to -5 dB under the voice; was %.1f dB" % (20 * np.log10(rv / rb)))
    hb = heart_track(n); hb *= rv * 5.0 / np.abs(hb).max()                       # set against his voice, after the bed
    out = master((bed + v + hb)[:, :secs(T_END)], target_rms_db=-17.5, peak_ceiling=.86, hshelf_db=4.0, mud_cut=.15)
    f = secs(.5); out[:, -f:] *= np.linspace(1, 0, f)
    B.write_ogg(out, os.path.join(B.OUT, "pillar_outro.ogg"), q=5, max_peak=.92); B.audio_stats(out, "outro")
    marks = dict(grab=T_GRAB, rip=T_RIP, beat=T_BEAT, song=T_SONG, bar=W2, squeeze=T_SQUEEZE, pop=T_POP, fall=T_FALL, over=T_OVER, encore=T_ENC, drop=T_DROP, park=T_PARK, end=T_END)
    json.dump({"file": "res://audio/pillar/pillar_outro.ogg", "marks": {k: round(v, 4) for k, v in marks.items()}, "captions": sorted(caps, key=lambda c: c["t"]), "lips": lips},
              open(os.path.join(B.ROOT, "godot/hula/data/data_pillar_outro.json"), "w"), separators=(",", ":"))
    print(marks)

def calls(W):                        # Jeff's calls at the phase changes
    info = {}
    for n, tx in (("p2", "Dance break, bitch! Keep up or burn up!"), ("p3", "You cracked my shell! Now you get ALL of me!"), ("rude", "Ow! Rude!")):
        y = B.level_vox(B.load_mono(os.path.join(W, "soulx9/out", n + ".wav")), rms_db=-14.0); e = np.zeros((2, len(y) + secs(.7)))
        for dt, g, p in ((0, 1, 0), (.23, .25, -.5), (.46, .1, .5)):
            s = secs(dt); a = (p + 1) * np.pi / 4; e[0, s:s + len(y)] += y * g * np.cos(a) * 1.3; e[1, s:s + len(y)] += y * g * np.sin(a) * 1.3
        B.write_ogg(np.clip(e, -.9, .9), os.path.join(B.OUT, "vox_jeff_%s.ogg" % n), q=4, max_peak=.9)
        info[n] = {"file": "res://audio/pillar/vox_jeff_%s.ogg" % n, "text": tx, "dur": round(len(y) / SR, 3)}
    p = os.path.join(B.ROOT, "godot/hula/data/data_pillar_outro.json"); d = json.load(open(p)); d["calls"] = info; json.dump(d, open(p, "w"), separators=(",", ":"))

def layers():                        # played on top of the fight loop, same 16 bars
    K = B.kit(); S16 = BEAT / 4
    for name in ("club", "rage"):
        S = Song(B.LOOP_N, tail_s=0.0, wrap=True)
        for b in range(16):
            t = b * BAR; c = B.CH[B.LOOP_CH[b]]
            for q in range(4):
                if name == "club":
                    S.add("kick", t + q * BEAT, d_kick(1.2, .32), gain=1.1); S.add("hats", t + (q + .5) * BEAT, d_hat(True), gain=.8, pan=.2)
                    if q % 2: S.add("snare", t + q * BEAT, d_snare(.18, 1.2), gain=.6)
                else:
                    for s in (0, 1, 2, 3): S.add("kick", t + q * BEAT + s * S16, d_kick(.9, .13), gain=.9 if s == 0 else .55)
            for s in range(16):
                m = c["bass"] + 12 + (0, 12, 0, 7, 0, 12, 3 if "m" in B.LOOP_CH[b] else 4, 0)[s % 8]
                if name == "club":
                    y = note(midi(m + 12), S16 * .8, kind="saw", a=.003, d=.07, s=.25, r=.03, max_h=20); y = lp(y, 500 + 2600 * (.5 + .5 * np.sin(2 * np.pi * (b * 16 + s) / 64)), 2)
                    S.add("arp", t + s * S16, y, gain=1.6, pan=(-.4, .4)[s % 2])
                elif s % 4 in (0, 2, 3): B.gtr_hit(S, t + s * S16, S16 * .7, B.LOOP_CH[b], gain=.8)
            if name == "rage" and b % 4 == 0:
                n = secs(BAR * 2); x = np.arange(n) / SR; f = 620 + 240 * np.sin(2 * np.pi * x / BAR * 2)
                S.add("lead", t, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, x * 4) * np.clip((BAR * 2 - x) * 3, 0, 1), gain=.5)
        B.write_ogg(master(S.mixdown()[:, :B.LOOP_N], target_rms_db=-23.5, peak_ceiling=.6, hshelf_db=5.0), os.path.join(B.OUT, "pillar_loop_%s.ogg" % name), q=3)

if __name__ == "__main__":
    W = sys.argv[1]
    if "layers" in sys.argv[2:]: layers()
    else: outro(W); calls(W)

"""Chili dogs v5 (2026-12-25): same words, tempo, length and hook as the song in the game; new arrangement, vocals, mix and master.
  VSCO=<vsco-2-ce> python3 build_v5.py OUTDIR WORK      -> OUTDIR/v5_mix.wav (float) and v5.wav (mastered). WORK/sing, WORK/dbl = the takes as wav.
Uses the instruments of build_beat.py (everything above its "the song" line), the vocals of singer_v5.py and takes/user_hits.flac (the hits the user added to their own remaster)."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); WORK = sys.argv[2]; __file__ = os.path.join(HERE, "build_beat.py")
exec(open(__file__).read().split("# ================================================ the song")[0].replace("@njit(cache=True)", "@njit"))
from scipy.ndimage import maximum_filter1d, uniform_filter1d, minimum_filter1d
import singer_v5
t0 = time.time(); ORC = S.orchestra(); TR = 0; hz = lambda m: 440 * 2 ** ((np.asarray(m, float) + TR - 69) / 12)
for k in ("retro", "arp", "sub", "hero", "harm", "throw", "hits"): bus[k] = np.zeros((2, N), np.float32)
KEY = {"final": 2, "outro": 2}      # the last chorus goes up a whole step
CH.update({"E": (56, 59, 64, 68), "Dm": (53, 57, 62, 65), "Gm7": (55, 58, 62, 65), "EbM": (55, 58, 62, 63)}); RT.update({"E": 28, "Dm": 38 - 12, "Gm7": 31, "EbM": 27})
A8 = ["Gm", "Gm", "Eb", "F", "Gm", "Bb", "Eb", "F"]; V8 = ["Gm", "Gm", "Eb", "F", "Gm", "Bb", "Eb", "D"]; P8 = ["Gm", "F", "Eb", "F", "Gm", "Eb", "Cm", "D"]; D8 = ["Gm", "Gm", "Eb", "F", "Gm", "Bb", "Eb", "D"]
F8 = A8[:6] + ["Gm", "F"]      # "okay" is a long D: over E flat it scraped
PROGS = {"chorus": A8, "verse": V8, "poke": P8, "final": F8, "outro": A8[:4], "ballad": ["Bb", "F", "Gm", "Gm", "Gm", "Eb", "Eb", "F"], "intro": ["Gm"] * 4}
# ------------------------------------------------ new players
def synth(i, m, d, v, t, g=1.0, pan=0.0, bend=None):      # the answers to his hook. Real horns until 2026-12-25; user: "the horn takes away some of the retro/techno vibe"
    short = i.endswith("S"); low = i.startswith("tbn"); d = min(d, .14) if short else d; n = int((d + .06) * SR); tt = np.arange(n) / SR; p = m + (np.array([bend(x) for x in tt[::64]]).repeat(64)[:n] if bend else 0) + (0 if short else .14 * np.sin(2 * np.pi * 6 * tt) * np.clip(tt / .15 - 1, 0, 1))
    if low: y = saw(hz(p), n, R.random()) * .55 + pulse(hz(p + .08), n, .5) * .6      # below: a fat analog stab
    else: y = pulse(hz(p), n, .25) * .6 + pulse(hz(p + .10), n, .5) * .45 + pulse(hz(p + 12), n, .125) * .22      # above: arcade squares
    fc = (700 if low else 1600) + (3600 if low else 6000) * np.exp(-tt / (.05 if short else .22)); y = svf(y, fc, 2.0, SR, 0); y = y if low else .5 * y + .5 * np.round(y * 12) / 12
    put("retro", y * adsr(n, .002, .09 if short else .3, .35 if short else .7, .04) * (v / 110) ** 1.3 * .2, t, g, pan)
def section(b0, q, ms, d, v=112, fall=False):      # squares on top, saws below; long ones with a fall
    for j, m in enumerate(ms):
        top = m >= 65; short = d < .4; i = ("tptS" if top else "tbnS") if short else ("tpt" if top else "tbn"); L = d * B
        synth(i, m, L * .92, v + R.integers(-5, 6), T(b0, q) + R.uniform(0, .008), (.95 if top else .85), (-.4, .4, -.15, .25)[j % 4], (lambda x, L=L: -7 * max(0, x - L * .55) / L) if fall else None)
def vo(c, n=3, lo=60):      # close voicing of a chord from lo up
    s = sorted({(x % 12) for x in CH[c]}); o = [p + 12 * k for k in range(4, 9) for p in s if p + 12 * k >= lo]; return sorted(o)[:n]
def riff(b0, prog, bars, kind="a"):      # the answer in the gaps of the lyric
    for i in bars:
        c = prog[i]; v = vo(c, 3, 62); lo = vo(c, 2, 50)
        for q, d, f in {"a": ((.5, .25, 0), (1, .25, 0), (1.75, .25, 0), (2.5, .25, 0), (3, .9, 1)), "b": ((0, .25, 0), (.75, .25, 0), (1.5, .25, 0)), "c": ((2.5, .25, 0), (3, .25, 0), (3.5, .25, 0)), "l": ((0, 3.6, 0),)}[kind]: section(b0 + i, q, lo + v, d, 118 if f else 108, bool(f))
def line(b0, ns, oct=True, v=112, g=1.0):      # one tune, squares with saws an octave under
    for q, d, m in ns:
        synth("tptS" if d < .4 else "tpt", m, d * B * .93, v, T(b0, q), g, -.2); synth("tptS" if d < .4 else "tpt", m, d * B * .9, v - 14, T(b0, q) + .011, .7 * g, .45)
        if oct: synth("tbnS" if d < .4 else "tbn", m - 12, d * B * .93, v, T(b0, q), .8 * g, .15)
def pluck(b0, prog, g=.2, octv=12, pat=(0, 2, 1, 3, 2, 3, 1, 2), hole=()):
    for i, c in enumerate(prog):
        for q in range(16):
            if any(a <= i * 4 + q / 4 < b for a, b in hole): continue
            m = CH[c][pat[q % 8]] + octv + (12 if q % 8 == 7 else 0); n = int(.30 * SR); tt = np.arange(n) / SR; f = hz(m); y = saw(f, n, .3) * .5 + saw(f * 1.006, n) * .5; put("arp", svf(y, 380 + (1700 + 1500 * (q % 4 == 0)) * np.exp(-tt / .045), 2.2, SR, 0) * adsr(n, .002, .07, .12, .08), T(b0 + i, q / 4), g * (1 if q % 4 == 0 else .7), (-.65, .65)[q % 2])
def sub(b0, prog, hole=()):      # a sine in the holes of the kick, one octave, never under it
    for i, c in enumerate(prog):
        for q in range(4):
            if any(a <= i * 4 + q + .5 < b for a, b in hole): continue
            n = int(.62 * B * SR); m = RT[c]; m = m if hz(m) > 40 else m + 12; tt = np.arange(n) / SR; put("sub", np.sin(2 * np.pi * hz(m) * tt) * adsr(n, .012, 9, 1, .04), T(b0 + i, q + .34), .5)
def hero(b0, ns, g=.42, harm=None):      # drop lead: three saws an octave wide, a little slide into each note
    last = ns[0][2]
    for q, d, m in ns:
        for mm, gg in ((m, 1.0),) + (((harm(m), .55),) if harm else ()):
            n = int((d * B + .05) * SR); tt = np.arange(n) / SR; p = mm + (last - m) * np.exp(-tt / .018) * .8 + .16 * np.sin(2 * np.pi * 5.6 * tt) * np.clip(tt / .22 - 1, 0, 1); y = np.zeros((2, n))
            for k, dt in enumerate((-.17, .15, -.07, .08, 0, .02)): y[k % 2] += saw(hz(p + dt), n, R.random()) * .2
            y += pulse(hz(p - 12), n, .5) * .16; put("hero", np.stack([svf(z, 1500 + 5200 * np.exp(-tt / .16), 1.1, SR, 0) for z in y]) * adsr(n, .004, .25, .72, .05), T(b0, q), g * gg)
        last = m
def roll(b0, a, z, g=.5):      # conga run into the next section
    k = "ttcqxtcqtcqqtcqq"
    for i in range(int((z - a) * 4)): put("perc", CON[k[i % 16]][i % 2], T(b0, a + i / 4), g * (.55 + .5 * i / ((z - a) * 4)), (.4, -.4, .2, -.2)[i % 4])
def clapfat(t, g=.62):      # body under the clap, and it lands with the crowd
    n = int(.16 * SR); tt = np.arange(n) / SR; put("drum", np.sin(2 * np.pi * np.cumsum(165 + 120 * np.exp(-tt / .012)) / SR) * np.exp(-tt / .04), t, .5 * g)
def shaker(b0, b1, g=.13, hole=()):
    for q in range((b1 - b0) * 16):
        if any(a <= q / 4 < b for a, b in hole): continue
        n = int(.05 * SR); e = np.hanning(n) if q % 4 != 2 else np.exp(-np.arange(n) / SR / .018); put("perc", flt(nz(n), 5200, 13000) * e * 2.2, T(b0, q / 4) + (.012 if q % 2 else 0), g * (1, .55, 1.3, .6)[q % 4], .5)
def reverse(b1, beats=2, g=.45): n = int(beats * B * SR); y = CRASH[:, :n][:, ::-1] * np.linspace(0, 1, min(n, CRASH.shape[1])) ** 2; put("fx", y, T(b1) - y.shape[1] / SR, g)
def pumpchords(b0, prog, g): supers(b0, prog, g)
def bodies(b0, b1, hole=()):
    for q in range((b1 - b0) * 4):
        if q % 2 and not any(a <= q < b for a, b in hole): clapfat(T(b0, q))
# ================================================ the song
# intro: the pan heats up, but quieter than the first chorus so that one lands
b = AT["intro"]; sizzle(0, T(4) + 1.0, .7); [kick(T(b, q), .55 + .02 * (q - 4)) for q in range(4, 13)]; acid(b + 1, 2, AC, 140, 1100, 8, .30); cha(T(b, 11.5), .8); put("perc", GS[:, :int(.5 * SR)], T(b, 3), .5, -.3)
for q in range(8, 12): put("drum", HO, T(b, q + .5), .3)
for q, m in ((3.5, 55), (7.5, 58), (13.5, 62)): synth("tbnS", m, .15, 105, T(b, q), .6)      # a rude synth between his words
riser(T(b, 8), 7.5 * B, .5); blip(T(b, 11.5), (67, 74, 79), .25, .16); hook(b, [(14, "C")]); reverse(4); roll(b, 13, 16, .3)
def chorus(b, last, big):
    PR = F8 if big else A8; hole = [(20, 22), (24, 25.0)] if last == "jeff" else [(26, 28.6), (31, 32)]; impact(T(b), 1.1 if big else .9); groove(b, b + 8, 3, hole); bodies(b, b + 8, hole); bassline(b, PR, hole); stabs(b, PR, g=.40, hole=hole); supers(b, PR, .26 if big else .18); sub(b, PR, hole)
    hook(b, [(0, "C"), (2, "C"), (4, "L"), (6, "C"), (8, "h3"), (9.5, "C"), (13, "C", 72), (22 if last == "jeff" else 20, "C")]); shaker(b, b + 8, .12, hole)
    blip(T(b, 16), (79, 82, 86, 91), .25, .17); blip(T(b, 17), (86, 91), .25, .17)      # video games
    riff(b, PR, (1,), "a"); section(b + 3, 2.75, vo("F", 3, 62), .25); section(b + 3, 3.25, vo("F", 3, 65), .7, 118, True)      # the synths answer him
    if last == "jeff":
        squirt(T(b, 18.0), .26, .6); squirt(T(b, 18.75), .42, .7); section(b + 5, 0, [50, 58, 62, 65], .25); section(b + 5, .75, [50, 58, 62, 65], .25)
        for i, m in enumerate((74, 77, 79, 82)): y, p = ORC["vlnS"].note(m, .12, 110); put("band", y, T(b, 24 + i * .25) - p / SR, .55)      # one beat of disco, ripped off
        put("fx", (flt(nz(int(.2 * SR)), 900, 5000) * np.abs(np.sin(np.linspace(0, 9, int(.2 * SR)))))[:int(.12 * SR)] * 1.3, T(b, 25.22), .8); hook(b, [(26, "C"), (28, "C"), (30, "L")]); riff(b, PR, (7,), "c"); roll(b, 30.5, 32, .4)
    else: squirt(T(b, 29.75), .26, .6); bus["stab"][:, int(T(b, 26) * SR):int(T(b, 28.6) * SR)] *= .12; put("drum", CRASH, T(b, 29), .4); section(b + 7, .72, vo("F", 2, 50) + vo("F", 3, 65), .25, 120); section(b + 7, 1, vo("F", 2, 50) + vo("F", 3, 65), .7, 120, True); section(b + 7, 2.5, vo("F", 3, 65), .25, 116)      # "are okay" stands alone, then the band slams back in
    if big:      # last time round: a counter tune on top, plucks, second crash
        pluck(b, PR, .17, 24, hole=hole); put("drum", CRASH, T(b + 4), .4)
        line(b, [(4, .25, 67), (4.5, .25, 70), (5, .25, 72), (5.5, .8, 74), (6.75, .25, 72), (7, .8, 70)], v=104, g=.8); line(b, [(19, .25, 70), (19.5, .25, 72), (20.0, .7, 74), (20.75, .25, 77), (21, .8, 74)], v=104, g=.8)
b = AT["chorus"]; chorus(b, "jeff", False); reverse(AT["verse"])
# verse: strip it back, then let it grow: 4 bars acid and congas, 4 bars with stabs and a square lead
b = AT["verse"]; h = [(10, 11), (30, 32)]; put("drum", CRASH, T(b), .35); groove(b, b + 4, 1, h); groove(b + 4, b + 8, 2, [(14, 16)]); bodies(b + 4, b + 8, [(14, 16)]); roll(b, 14, 16, .4); acid(b, 8, AC, 220, 2300, 9, .46, h); bassline(b, V8, h); sub(b + 4, V8[4:], [(14, 16)]); stabs(b + 4, V8[4:], (.75, 1.5, 3.5), .38, [(14, 16)]); shaker(b + 2, b + 8, .12, [(2, 3), (22, 24)])
for q, x in ((4, "q"), (4.75, "c"), (5.5, "q"), (6, "t"), (6.75, "t"), (7, "c"), (7.5, "q")): put("perc", CON[x][0], T(b, q), .32, .2)
for q, d, m in ((6.5, .25, 70), (6.75, .25, 72), (7, .7, 74), (12.5, .25, 72), (13, .25, 69), (13.5, .25, 72), (14, .8, 77), (26.75, .25, 75), (27, .25, 77), (27.5, .4, 79)): synth("tptM", m, d * B, 112, T(b, q), .9, .35)
hook(b, [(0, "C"), (8, "C"), (6, "L"), (20, "C"), (24, "h3"), (25.5, "C"), (28, "C", 72)]); blip(T(b, 16), (79, 82, 86, 91), .25, .17); blip(T(b, 17), (91, 86, 91), .25, .16); reverse(b + 8); cha(T(b, 30.5)); section(b + 7, 0, [50, 57, 62, 66], .25); section(b + 7, .75, [50, 57, 62, 66], .25)
# poke: a handheld console joins in (own melody, as before), now with a bass voice of its own
b = AT["poke"]; hole = [(6.5, 8)]; impact(T(b), .7); groove(b, b + 4, 3, hole); bodies(b, b + 4, hole); groove(b + 4, b + 6, 1); bassline(b, P8[:6], hole); sub(b, P8[:4], hole)
for i, c in enumerate(P8):
    for q in range(16):
        if 6.5 <= i * 4 + q / 4 < 8: continue
        chip(CH[c][q % 4] + 12 + 12 * (q // 4 % 2), B / 4 * .9, T(b + i, q / 4), .11, .125, (-.4, .4)[q % 2])
        if q % 4 == 2: chip(RT[c] + 24, B / 4 * .9, T(b + i, q / 4), .13, .5)
for q, d, m in ((0, .5, 79), (.5, .5, 79), (1, .75, 86), (2, .5, 77), (2.5, .5, 77), (3, .75, 84), (4, .5, 82), (4.5, .5, 81), (5, 1.2, 79)): chip(m, d * B * .92, T(b, q), .20, .25, 0, .25)
hook(b, [(8, "h3"), (9.5, "C"), (12, "h2"), (13, "C", 72), (22, "C")]); [squirt(T(b, 16 + q), .16 + .03 * q, .5) for q in (0, 1, 2, 2.5, 3, 3.25, 3.5, 3.75)]; stabs(b, P8[:4], (0, 1.5, 3), .34, hole)
section(b + 2, 3, vo("Eb", 3, 63), .4, 112); section(b + 3, 2.75, vo("F", 3, 65), .25); section(b + 3, 3.25, vo("F", 3, 65), .6, 116, True)
for q in range(32): put("drum", CLAP, T(b + 6, q / 4), .12 + .42 * (q / 32) ** 1.5) if q % (4 if q < 16 else 2 if q < 24 else 1) == 0 and q < 30 else None
for q in range(6): kick(T(b + 6, q), .8)
for i in range(24): stab((62, 66, 69), .07, T(b + 6, i / 4), .10 + .30 * (i / 24) ** 1.5, 900 + 230 * i)      # a gated synth chord opens up under "I'm not gaaay"
riser(T(b + 6), 7.6 * B, .8); talk([("e", 62, 74, 0, .8), ("e", 74, 74.6, .8, 2.6), ("i", 74.6, 86, 2.6, 3.5)], T(b + 7), .45, False)
# drop: a tune you can hum, made of his own hook. 4 bars hoover, 4 bars with the squares on top
b = AT["drop"]; hole = [(31, 32)]; impact(T(b), 1.2); groove(b, b + 8, 3, hole); bodies(b, b + 8, hole); bassline(b, D8, hole); sub(b, D8, hole); supers(b, D8, .40); shaker(b, b + 8, .12, hole); acid(b + 4, 4, AC, 300, 3400, 10, .26, [(12, 16)])
TUNE = [(0, .45, 70), (.5, .2, 62), (.75, .7, 58), (1.5, .4, 62), (2, .45, 70), (2.5, .2, 62), (2.75, .7, 58), (3.5, .3, 67), (4, .3, 67), (4.5, .3, 67), (5, .45, 74), (5.5, .2, 70), (5.75, .9, 67),
        (8, .45, 75), (8.5, .2, 70), (8.75, .7, 67), (9.5, .4, 70), (10, .45, 75), (10.5, .2, 74), (10.75, .7, 70), (11.5, .3, 69), (12, .3, 69), (12.5, .3, 69), (13, .45, 77), (13.5, .2, 74), (13.75, 1.0, 72)]
TUNE2 = TUNE[:13] + [(16 - 8 + q, d, m) for q, d, m in ((0, .45, 75), (.5, .2, 74), (.75, .7, 70), (1.5, .4, 72), (2, .45, 74), (2.5, .2, 72), (2.75, .7, 70), (3.5, .3, 69), (4, .3, 69), (4.5, .3, 69), (5, .45, 78), (5.5, .2, 74), (5.75, .9, 69))]
for q, d, m in TUNE: hoover(m, d * B, T(b, q), .50)
hero(b, TUNE, .26); TUNE2 = [((q, d, m + 4) if q in (4, 4.5) and False else (q, d, m)) for q, d, m in TUNE2]
def under(m): return {70: 67, 62: 58, 58: 55, 67: 62, 74: 70, 75: 70, 72: 67, 69: 66, 78: 74}.get(m, m - 3)
hero(b + 4, TUNE2, .40, under); line(b + 4, [(q, d, m) for q, d, m in TUNE2 if d != .2], v=110, g=.75); pluck(b + 4, D8[4:], .16, 24, hole=[(15, 16)])
for r in range(4): cha(T(b + 2 * r, 3.5)); hook(b + 2 * r, [(7, "L")])
roll(b, 14.5, 16, .45); reverse(b + 4); put("drum", CRASH, T(b + 4), .5); section(b + 7, 3, [50, 57, 62, 66, 69], .3, 120)
# ballad: as it was, with a cello under it and strings that move
b = AT["ballad"]; BAL = [("Bb", 34, (58, 62, 65, 70)), ("F", 33, (57, 60, 65, 69)), ("Gm", 31, (58, 62, 67, 70)), None, ("Gm", 31, (58, 62, 67, 70)), ("Eb", 27, (58, 63, 67, 70)), ("Eb", 27, (55, 58, 63, 67)), ("F", 29, (57, 60, 65, 69))]
def bandn(i, m, d, v, t, g): y, p = ORC[i].note(m, d, v); put("band", y, t - p / SR, g)
for i, x in enumerate(BAL):
    if x is None: continue
    L = 2 if i == 2 else 4; bandn("piano", x[1] + 12, 3.6 * B, 74, T(b + i), .8); bandn("vc", x[1] + 12 if x[1] > 30 else x[1] + 24, L * B * .97, 80, T(b + i), .42)
    for q in range(L * 2): bandn("piano", x[2][(0, 2, 1, 3, 2, 3, 1, 2)[q]], .9 * B, 60 + 12 * (q == 0) + 5 * (q == 4), T(b + i, q / 2) + R.uniform(0, .012), .75)
    for m in x[2][1:]: bandn("vln", m + 12 if m < 62 else m, L * B * .97, 62 + 3 * i, T(b + i), .26)
    if i > 3: bandn("vla", x[2][1], 2 * B, 74, T(b + i), .3); bandn("vla", x[2][2], 2 * B, 74, T(b + i, 2), .3)
    if i != 2: put("perc", CON["t"][0], T(b + i), .35); put("perc", CON["x"][0], T(b + i, 2), .5)
for q, d, m in ((0, 1.5, 74), (1.5, .5, 72), (2, 1.6, 70), (4, 1, 69), (5, 1, 72), (6, 2, 77), (16, 1.5, 74), (17.5, .5, 72), (18, 2, 70), (20, 1.5, 67), (21.5, .5, 70), (22, 1.8, 75), (24, 1.5, 74), (25.5, .5, 70), (26, 1.8, 70), (28, 1.5, 72), (29.5, .5, 74)): bandn("solo", m, d * B * .98, 84, T(b, q), .40)
for q, m in ((12, 70), (12.5, 65), (13, 62), (14.5, 58)): bandn("vlnP", m, .3, 90, T(b, q), .9)      # But not really
synth("tbn", 46, 1.1 * B, 90, T(b, 14.75), .28, 0, lambda x: -2.5 * x)      # and a sad synth
squirt(T(b, 22), .5, .35)
for k in ("band", "perc"): tapestop(k, T(b, 30), 1.9 * B)      # Oh wait...
bus["band"][:, int(T(b, 32) * SR):int(T(b, 33) * SR)] = 0
b = AT["awkward"]; crickets(T(b, -.5), 7.5 * B, 1.0); sizzle(T(b, 2), T(AT["final"]) - T(b, 2), .7, 1.5); put("perc", COW[0], T(b, 3), .30); put("perc", GS, T(b, 5), .55, -.3)
# build: climbs to E, which throws the last chorus up a step
b = AT["build"]; acid(b, 4, AC, 160, 4200, 11, .42, [(12, 16)]); riser(T(b), 15 * B, 1.0); BU = ("Gm", "Eb", "F", "E")
for q in range(14): kick(T(b, q), .55 + .03 * q)
for q in range(56):
    if q % (4 if q < 16 else 2 if q < 40 else 1) == 0: put("drum", CLAP, T(b, q / 4), .12 + .45 * (q / 56) ** 1.6)
for i, c in enumerate(BU):
    stab(CH[c], 3.4 * B if i < 3 else 1.6 * B, T(b + i), .30 + .06 * i, 1200 + 1100 * i)
    for q in ((0, 1.5, 3) if i < 3 else (0, .5, 1, 1.5)): section(b + i, q, vo(c, 2, 50) + vo(c, 3, 60 + 2 * i), .25, 92 + 9 * i)
pluck(b + 2, BU[2:], .16, 12, hole=[(6, 8)]); roll(b, 12, 14, .45); TR = 2; cha(T(b, 14.5), 1.3); chas(T(b, 14.5)); [section(b + 3, 2.5 + i / 2, [62, 66, 69], .2, 110) for i in range(3)]
b = AT["final"]; chorus(b, "okay", True); cha(T(b, 30.5), 1.0); squirt(T(b, 29), .5, .7); reverse(AT["outro"])
b = AT["outro"]; h = [(13, 16)]; impact(T(b), 1.2); groove(b, b + 4, 3, h); bodies(b, b + 4, h); bassline(b, A8[:4], h); sub(b, A8[:4], h); supers(b, A8[:4], .30); stabs(b, A8[:4], g=.36, hole=h); pluck(b, A8[:4], .16, 24, hole=h); shaker(b, b + 4, .12, h); acid(b, 4, AC, 300, 3200, 10, .24, h)
hook(b, [(0, "C"), (2, "C"), (3.5, "h3"), (5, "C", 72), (7, "L"), (8, "C"), (10, "C"), (11.5, "h3"), (13, "C", 72), (15, "L")]); line(b, [(6.75, .25, 74), (7, .25, 77), (7.5, .4, 79)], v=112); line(b, [(8, 1.8, 82), (10, 1.4, 79)], v=100, g=.6)
for i in range(3): section(b + 2, 3.5 + i * .5, [53, 57, 65, 69, 72], .22, 118)
section(b + 3, 2.5, [50, 55, 62, 67, 70], .25, 120); section(b + 4, 0, [43, 55, 62, 67, 70, 74], 1.6, 124, True); kick(T(b + 4)); put("drum", CRASH, T(b + 4), .5); sizzle(T(b, 13), 3.2, .9, .8); squirt(T(b, 17.2), .5, .6); TR = 0      # last word, then the button
print("band", round(time.time() - t0), "s", flush=True)
singer_v5.place(put, T=T, AT=AT, B=B, W=WORK, KEY=KEY, PROGS=PROGS, CH=CH); print("vocals", round(time.time() - t0), "s", flush=True)
hy, _ = sf.read(HERE + "/takes/user_hits.flac"); put("hits", hy, 0)
if "CACHE" in os.environ: np.savez(os.environ["CACHE"], kicks=np.array(kicks), **bus)      # check/remix.py mixes from this without playing it all again
# ================================================ mix
duck = np.ones(N, np.float32); n = int(.34 * SR); dip = 1 - .84 * np.exp(-np.arange(n) / SR / .080) * np.clip(np.arange(n) / 60, 0, 1)
for t, g in kicks: i = int(t * SR); m = min(n, N - i); duck[i:i + m] = np.minimum(duck[i:i + m], 1 - (1 - dip[:m]) * g)
def rev(x, d, lo=350, hi=7000, pre=.012):
    m = int(d * 1.3 * SR); r = np.random.default_rng(3); t = np.arange(m) / SR; return np.stack([fftconvolve(x[c], flt(r.standard_normal(m), lo, hi) * np.exp(-t * 6.9 / d) * np.clip((t - pre) / .004, 0, 1))[:N] for c in (0, 1)]) * .02
def dly(x, beats, fb=.42, k=5):
    o = np.zeros_like(x); d = int(beats * B * SR)
    for i in range(1, k + 1): o[i % 2, d * i:] += x.mean(0)[:N - d * i] * fb ** i; o[1 - i % 2, d * i:] += x.mean(0)[:N - d * i] * fb ** i * .3
    return np.stack([flt(c, 500, 4500) for c in o])
PHONE = float(os.environ.get("PHONE", ".10")); WANT = {"kick": -14.0, "drum": -20.9, "perc": -24, "bass": -18.5, "sub": -20.8, "acid": -25, "stab": -23.5, "lead": -28, "chip": -24.5, "band": -20.5, "fx": -26, "retro": -22, "arp": -29, "hero": -21.5, "vox": float(os.environ.get("VOXDB", "-13.4")), "gang": -24.5, "harm": -25, "hits": None, "throw": None}
D = {"bass": .85, "sub": 1.0, "acid": .7, "stab": .95, "chip": .5, "lead": .25, "perc": .15, "fx": .4, "arp": .8, "hero": .5, "retro": .25}
EQ = {"lead": (180, 9000), "acid": (130, None), "stab": (200, None), "arp": (420, None), "retro": (140, None), "hero": (260, None), "bass": (52, None), "chip": (180, 11000), "gang": (180, None), "perc": (95, None)}
def level(x, want):      # to a set level, measured only where it plays
    q = np.sqrt((x[:, :N // 4410 * 4410].reshape(2, -1, 4410) ** 2).mean((0, 2))); q = q[q > q.max() * .06]; return x * 10 ** (want / 20) / np.sqrt((q ** 2).mean()) if len(q) else x
X = {}
for k, v in bus.items():
    x = v.astype(np.float64)
    if k in EQ: x = np.stack([flt(c, *EQ[k]) for c in x])
    if k in ("bass", "kick"): m = flt(x.mean(0), 70, 160, 1); x = x + m * float(os.environ.get("BODY", ".32")) + (flt(np.tanh(9 * flt(x.mean(0), None, 260)), 300, 1100) * PHONE if k == "bass" else 0)      # the notes sat an octave too low for a phone: a little body, and overtones it can play
    x = x * (1 - D.get(k, 0) * (1 - duck)); X[k] = level(x, WANT[k]) if WANT[k] is not None else x
X["throw"] *= np.sqrt((X["vox"] ** 2).mean() / max((bus["vox"] ** 2).mean(), 1e-12)); X["hits"] *= .62
e = np.sqrt(np.maximum(flt(X["vox"].mean(0) ** 2, None, 5, 1), 1e-12)); e = np.clip(e / (np.percentile(e, 97) * .5), 0, 1)
for k, a in (("stab", .55), ("acid", .55), ("chip", .5), ("lead", .5), ("band", .4), ("perc", .25), ("fx", .4), ("drum", .15), ("retro", .5), ("arp", .5), ("hero", .5)): m = np.stack([flt(c, 700, 5200, 1) for c in X[k]]); X[k] = X[k] - m * a * e      # the band makes room where the words are
GAP = float(os.environ.get("GAP", "2.0")); es = np.sqrt(np.maximum(flt(X["vox"].mean(0) ** 2, None, 1.1, 1), 1e-12)); es = np.clip(es / (np.percentile(es, 90) * .6), 0, 1); up = 10 ** (GAP * (1 - es) / 20)      # where he does not sing the band steps up: those bars fell 2-4 dB
for k in ("stab", "retro", "acid", "perc", "drum", "arp", "chip", "bass", "hero"): X[k] = X[k] * up
spot = np.zeros(N)      # and everything with treble makes way for a tenth of a second for the consonants that got lost: J and F of "Jeff", the "it's" and K of "it's okay"
for a_, z_ in singer_v5.spots(T, AT): spot[int(a_ * SR):int(z_ * SR)] = 1
spot = uniform_filter1d(spot, 1000) * float(os.environ.get("SPOT", ".7"))
for k in ("drum", "perc", "fx", "stab", "retro", "chip", "arp", "band", "lead", "gang"): X[k] = X[k] - np.stack([flt(c, 1500, None, 1) for c in X[k]]) * spot
def ride(sec, g, only=None): a, z = int(T(AT[sec]) * SR), int(T(AT[sec] + dict(SEC)[sec]) * SR); r = np.ones(N); r[a:z] = 10 ** (g / 20); r = uniform_filter1d(r, 900); [X.__setitem__(k, X[k] * r) for k in X if (k in only if only else True)]
RIDES = os.environ.get("RIDES", "intro:-.5 drop:1.6 ballad:-1.8 awkward:-.5 build:1.6 final:.6")
for q in RIDES.split(): s_, g_ = q.split(":"); ride(s_, float(g_))
ride("drop", 2.2, ("stab", "acid", "retro", "arp", "perc")); ride("drop", float(os.environ.get("DROPB", "2.0")), ("hero", "retro", "arp", "acid", "drum")); ride("ballad", float(os.environ.get("BALB", "2.2")), ("band",))
send = X["stab"] * .28 + X["lead"] * .4 + X["drum"] * .14 + X["perc"] * .20 + X["band"] * .55 + X["chip"] * .3 + X["fx"] * .2 + X["gang"] * .3 + X["retro"] * .22 + X["arp"] * .35 + X["hero"] * .25 + X["harm"] * .4
cut = np.clip((T(AT["ballad"]) - .03 - np.arange(N) / SR) / .15, 0, 1); early = (np.arange(N) < T(AT["ballad"]) * SR).astype(float)      # the drop's echo stops dead before "It's okay": its tail turned "it's" into "what's"
wet = (rev(send * early, 1.5) * cut + rev(send * (1 - early), 1.5)) * (1 - .5 * (1 - duck)) * .75; room = rev(X["vox"], .55, 500, 6500, .018) * .65; room *= np.interp(np.arange(N) / SR, [T(AT["ballad"]) - .05, T(AT["ballad"]), T(AT["ballad"], 1.0), T(AT["ballad"], 1.6)], [1, .3, .3, 1]); plate = rev(X["vox"] + .6 * X["throw"], 1.9, 700, 8000, .055) * .20
echo = dly(X["lead"] * .5 + X["chip"] * .35 + X["hero"] * .25 + X["arp"] * .3 + X["retro"] * .30 + X["throw"] * .55, .75) * duck; echo *= np.where(np.arange(N) < (T(AT["ballad"]) + 1.6) * SR, cut, 1)
bal = np.zeros(N); bal[int(T(AT["ballad"]) * SR):int(T(AT["build"]) * SR)] = 1; bal = uniform_filter1d(bal, 4000); wet *= 1 - .4 * bal; echo *= 1 - .4 * bal      # the quiet part is close and dry: he is confiding in us
for k in ("drum", "stab", "hero", "fx", "retro", "arp", "acid", "bass", "sub", "perc"): X[k] *= np.where(np.arange(N) < T(AT["ballad"]) * SR, cut, 1)
for k in ("stab", "hero", "retro", "arp"):      # the drop lost 3 dB on a phone's one speaker: less of it lives in the sides
    a_, z_ = int(T(AT["drop"]) * SR), int(T(AT["ballad"]) * SR); s_ = (X[k][0, a_:z_] - X[k][1, a_:z_]) * .16; X[k][0, a_:z_] -= s_; X[k][1, a_:z_] += s_
wet, room, plate, echo = (z_ * (1 - spot) for z_ in (wet, room, plate, echo))      # no echo over those consonants either
y = sum(v for k, v in X.items() if k not in ("throw", "kick")) + X["kick"] + wet + room + plate + echo
lowm = flt(y.mean(0), None, 130); y = np.stack([flt(c, 130) for c in y]) + lowm; y = np.stack([flt(c, 28) for c in y]); y *= np.r_[np.ones(N - SR), np.linspace(1, 0, SR) ** 1.5]
sf.write(OUT + "/v5_mix.wav", y.T.astype(np.float32), SR, subtype="FLOAT")
if "STEMS" in os.environ: [sf.write(f"{OUT}/stem_{k}.wav", v.T.astype(np.float32), SR) for k, v in X.items()]
print("mix", round(time.time() - t0), "s", {k: round(float(20 * np.log10(np.sqrt((v ** 2).mean()) + 1e-9)), 1) for k, v in X.items()}, "peak", abs(y).max().round(2))

if "WINDOW" in os.environ: a, z = (int(T(int(q)) * SR) for q in os.environ["WINDOW"].split(":")); np.savez(OUT + "/window.npz", mix=y[:, a:z].astype(np.float32), wet=wet[:, a:z].astype(np.float32), room=(room + plate)[:, a:z].astype(np.float32), echo=echo[:, a:z].astype(np.float32), **{"s_" + k: v[:, a:z].astype(np.float32) for k, v in X.items()})
import master_v5; master_v5.run(OUT + "/v5_mix.wav", OUT + "/v5.wav")

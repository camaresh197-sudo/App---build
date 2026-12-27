"""Every sound of the platform fight, made from scratch with numpy. Run: python3 tools/jake_fight/build_sfx.py godot/hula/audio/fight"""
import sys, os
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve
SR = 44100; R = np.random.default_rng(4)
def T(d): return np.arange(int(SR * d)) / SR
def noise(d): return R.standard_normal(int(SR * d))
def filt(x, lo=None, hi=None, o=2):
    if lo: x = sosfilt(butter(o, lo, "highpass", fs=SR, output="sos"), x)
    if hi: x = sosfilt(butter(o, min(hi, SR * .45), "lowpass", fs=SR, output="sos"), x)
    return x
def sweep(f0, f1, d, k=1.0):      # sine whose pitch slides
    u = (T(d) / d) ** k; return np.sin(2 * np.pi * np.cumsum(f0 * (f1 / f0) ** u) / SR)
def env(d, a=.002, dec=.1): t = T(d); return np.minimum(t / a, 1) * np.exp(-np.maximum(t - a, 0) / dec)
def hump(d, p=.45, w=2.0): u = T(d) / d; return np.where(u < p, u / p, (1 - u) / (1 - p)) ** w
def movingband(d, f0, f1, q=.5):      # noise through a band that slides: a swish
    n = noise(d); out = np.zeros_like(n); B = 14; e = np.linspace(0, len(n), B + 1).astype(int); w = 900
    for i in range(B):
        f = f0 * (f1 / f0) ** ((i + .5) / B); s = filt(n, f * (1 - q * .6), f * (1 + q)); m = np.zeros_like(n); m[e[i]:e[i + 1]] = 1; m = np.convolve(m, np.hanning(w) / np.hanning(w).sum(), "same"); out += s * m
    return out
def mix(*a):
    n = max(int(o * SR) + len(x) for x, o in a); y = np.zeros(n)
    for x, o in a: i = int(o * SR); y[i:i + len(x)] += x
    return y
def drive(x, k): return np.tanh(x * k) / np.tanh(k)
def room(x, d=.25, w=.16, hi=5000): h = noise(d) * np.exp(-T(d) / (d * .28)); h = filt(h, 200, hi); h /= np.sqrt((h ** 2).sum()); y = w * fftconvolve(x, h); y[:len(x)] += x; return y
def chip(f, d, duty=.5): p = (np.cumsum(np.broadcast_to(f, int(SR * d))) / SR) % 1; return np.where(p < duty, 1.0, -1.0)
def bell(f, d, dec): t = T(d); return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (dec * q)) for r, a, q in [(1, 1, 1), (2.01, .5, .6), (2.98, .35, .4), (5.1, .2, .22), (7.3, .12, .12)])
O = {}
def punch(w, body, crack, dec):
    th = sweep(body * 2.6, body, .22, .35) * env(.22, .001, dec); sm = filt(noise(.10), 700, 5200) * env(.10, .0008, .018) * crack; fl = filt(noise(.16), 180, 900) * env(.16, .001, .04) * .9
    return room(drive(mix((th * 1.2, 0), (sm, 0), (fl, .002)), 1.5 + w), .18, .12)
O["hit_l"] = punch(.3, 105, .7, .045); O["hit_m"] = punch(.9, 82, .9, .07)
O["hit_h"] = room(drive(mix((punch(1.6, 58, 1.2, .12), 0), (filt(noise(.35), 60, 500) * env(.35, .002, .10), .01), (sweep(1600, 180, .16) * env(.16, .001, .04) * .5, 0)), 1.8), .5, .25)
for n, d, a, b, g in [("whoosh_s", .16, 900, 2600, .5), ("whoosh_m", .22, 500, 2000, .7), ("whoosh_h", .34, 220, 1500, 1.0)]: O[n] = movingband(d, a, b) * hump(d, .5, 1.6) * g * 1.6
O["ko"] = room(drive(mix((sweep(240, 34, 1.1, .4) * env(1.1, .002, .4) * 1.3, 0), (filt(noise(1.2), 80, 2600) * env(1.2, .002, .28), 0), (movingband(.7, 4000, 400) * hump(.7, .1), .02), (chip(np.geomspace(1500, 90, int(SR * .5)), .5) * env(.5, .001, .16) * .25, 0)), 2.2), .9, .35)
O["fall_out"] = movingband(.9, 3000, 300) * hump(.9, .15) * .8
O["jump"] = mix((movingband(.18, 500, 1800) * hump(.18, .4) * .9, 0), (sweep(190, 420, .12) * env(.12, .004, .05) * .35, 0))
O["djump"] = mix((movingband(.24, 800, 3200) * hump(.24, .35), 0), (chip(np.geomspace(420, 1050, int(SR * .13)), .13, .25) * env(.13, .003, .06) * .14, 0))
O["land"] = mix((sweep(150, 60, .1) * env(.1, .001, .03), 0), (filt(noise(.09), 200, 1800) * env(.09, .001, .02) * .5, 0))
O["land_h"] = room(mix((sweep(140, 42, .25) * env(.25, .001, .07) * 1.2, 0), (filt(noise(.2), 120, 1500) * env(.2, .001, .05) * .8, 0)), .25, .15)
O["thud"] = room(drive(mix((sweep(110, 38, .3) * env(.3, .001, .09), 0), (filt(noise(.16), 150, 1100) * env(.16, .001, .045), 0), (filt(noise(.1), 300, 2400) * env(.1, .001, .02) * .5, .07)), 1.6), .25, .15)
O["dash"] = mix((movingband(.2, 1600, 500) * hump(.2, .15), 0), (filt(noise(.1), 1500, 6000) * env(.1, .002, .03) * .35, 0))
O["step"] = mix((sweep(170, 80, .05) * env(.05, .001, .012), 0), (filt(noise(.05), 900, 4000) * env(.05, .001, .008) * .5, 0))
O["dodge"] = movingband(.22, 2600, 900, .4) * hump(.22, .25) * .8; O["roll"] = mix((movingband(.34, 700, 1500, .5) * hump(.34, .4) * .8, 0), (O["step"] * .5, .10), (O["step"] * .4, .22))
O["tech"] = mix((O["land_h"], 0), (bell(1180, .35, .08) * .35, .01)); O["perfect"] = room(mix((bell(1320, .7, .16) * .5, 0), (bell(1980, .7, .18) * .45, .06), (movingband(.4, 5000, 900) * hump(.4, .1) * .4, 0)), .5, .3)
O["guard"] = room(mix((bell(520, .3, .06) * .6, 0), (sweep(300, 160, .1) * env(.1, .001, .03), 0), (filt(noise(.08), 2000, 7000) * env(.08, .001, .015) * .5, 0)), .2, .2)
O["shield_break"] = room(mix(*[(bell(f, .6, .10) * .35, i * .028) for i, f in enumerate([2400, 1890, 1500, 2100, 1190, 940])], (filt(noise(.5), 2500, 9000) * env(.5, .001, .12) * .8, 0), (sweep(500, 60, .4) * env(.4, .002, .12), 0)), .5, .3)
d = 1.0; t = T(d); O["smash_charge"] = (np.sin(2 * np.pi * np.cumsum(160 * 3.2 ** (t / d)) / SR) * (.5 + .5 * np.sin(2 * np.pi * (14 + 16 * t) * t)) * .5 + movingband(d, 700, 4200, .3) * .4) * np.minimum(t / .05, 1) * np.minimum((d - t) / .05, 1) * (.4 + .6 * t)
O["smash_go"] = mix((movingband(.20, 400, 4200) * hump(.20, .3), 0), (bell(990, .3, .05) * .3, 0))
d = 2.4; t = T(d); O["charge"] = (sum(chip(f * 2 ** (t / d), d, .5) for f in (110, 165.3)) * .10 + np.sin(2 * np.pi * np.cumsum(220 * 2 ** (1.6 * t / d)) / SR) * .3 + movingband(d, 300, 3500, .4) * .3) * np.minimum(t / .1, 1) * np.minimum((d - t) / .1, 1) * (.75 + .25 * np.sin(2 * np.pi * 11 * t))
O["power_up"] = room(drive(mix((movingband(.42, 200, 6000) * hump(.42, .9, 1.4), 0), (sweep(90, 900, .42) * T(.42) / .42 * .6, 0), (O["ko"][:int(SR * .6)] * .8, .42), *[(chip(f, .5, .25) * env(.5, .004, .2) * .13, .42 + i * .06) for i, f in enumerate([440, 554, 659, 880])]), 1.5), .7, .3)
O["power_end"] = mix(*[(chip(f, .12, .25) * env(.12, .002, .05) * .2, i * .09) for i, f in enumerate([880, 659, 440, 294])])
d = .7; t = T(d); O["hoop"] = movingband(d, 600, 2400, .4) * (.5 + .5 * np.sin(2 * np.pi * (7 + 14 * t) * t)) * np.minimum(t / .04, 1) * np.minimum((d - t) / .2, 1) * 1.2
O["slide"] = filt(noise(.35), 700, 4500) * hump(.35, .15) * .5
O["quake"] = room(drive(mix((sweep(95, 24, .9, .5) * env(.9, .002, .28) * 1.4, 0), (filt(noise(.9), 40, 420) * env(.9, .002, .24) * 1.3, 0), *[(filt(noise(.05), 500, 3000) * env(.05, .001, .012) * R.uniform(.2, .6), R.uniform(.06, .5)) for _ in range(12)]), 2.0), .6, .25)
O["draw"] = mix((filt(noise(.05), 1800, 8000) * env(.05, .001, .010), 0), (bell(1750, .12, .02) * .5, .0), (filt(noise(.05), 1200, 6000) * env(.05, .001, .012), .11), (bell(1200, .14, .025) * .6, .11))
O["gun"] = room(drive(mix((filt(noise(.35), 100, 7000) * env(.35, .0006, .045) * 1.5, 0), (sweep(420, 50, .22, .4) * env(.22, .0006, .06) * 1.3, 0), (sweep(700, 1500, .07) * env(.07, .002, .02) * .25, .03)), 2.4), .6, .3)
O["bullet_hit"] = mix((O["hit_l"], 0), (filt(noise(.18), 300, 1600) * env(.18, .004, .05) * (1 + np.sin(2 * np.pi * 46 * T(.18))) * .5, .01)); O["reflect"] = room(mix((bell(880, .5, .10) * .7, 0), (sweep(600, 2200, .2) * env(.2, .002, .08) * .4, 0)), .3, .25)
O["ledge"] = mix((sweep(200, 110, .07) * env(.07, .001, .02), 0), (filt(noise(.10), 700, 3500) * env(.10, .001, .025) * .7, 0), (bell(1600, .14, .025) * .22, 0))
O["respawn"] = room(mix(*[(bell(f, .6, .16) * .35, i * .07) for i, f in enumerate([523, 659, 784, 1047])], (movingband(.5, 500, 3000) * hump(.5, .5) * .3, 0)), .5, .3)
O["count"] = room(mix((chip(440, .16, .5) * env(.16, .002, .09) * .35, 0), (sweep(440, 436, .2) * env(.2, .002, .07) * .6, 0), (O["land"], 0)), .3, .2)
O["go"] = room(drive(mix(*[(chip(f, .55, .5) * env(.55, .003, .22) * .16, 0) for f in (440, 660, 880)], (O["hit_h"] * .8, 0), (movingband(.4, 600, 5000) * hump(.4, .2) * .6, 0)), 1.3), .5, .3)
O["game"] = room(drive(mix((O["ko"] * .7, 0), *[(chip(f, .9, .5) * env(.9, .004, .4) * .12, .02 + i * .11) for i, f in enumerate([330, 440, 554, 880])]), 1.4), .8, .35)
O["boot"] = room(mix(*[(chip(f, .10, .25) * env(.10, .002, .05) * .22, .06 * i) for i, f in enumerate([330, 330, 392, 494, 392, 587, 659])], (chip(np.array(988.0), .5, .25) * env(.5, .003, .2) * .24, .62), (chip(1319, .6, .25) * env(.6, .003, .25) * .22, .72), (sweep(60, 240, .6) * T(.6) / .6 * .25, 0)), .4, .2)
O["click"] = mix((filt(noise(.03), 2500, 9000) * env(.03, .0005, .005) * 1.3, 0), (bell(2300, .10, .014) * .6, 0), (sweep(420, 180, .05) * env(.05, .001, .012) * .9, .004), (filt(noise(.03), 1800, 8000) * env(.03, .0005, .006), .045))
# a neck crack: three dry knuckle pops almost on top of each other over a dull knock
O["neck"] = mix(*[(filt(noise(.02), 1200, 6500) * env(.02, .0003, .0028) * g, at) for at, g in ((0, 1.6), (.022, 1.1), (.041, .7))], (sweep(700, 240, .03) * env(.03, .0004, .006) * 1.1, 0), (sweep(520, 200, .03) * env(.03, .0004, .005) * .7, .022))
O["strap"] = filt(noise(.32), 1800, 8000) * (R.random(int(SR * .32)) > .72) * hump(.32, .3) * 1.4
O["bite"] = room(mix(*[(filt(noise(.05), 500, 5200) * env(.05, .001, .013) * R.uniform(.5, 1.0), .018 * i + R.uniform(0, .01)) for i in range(7)], (filt(noise(.22), 200, 1100) * env(.22, .01, .06) * (1 + np.sin(2 * np.pi * 33 * T(.22))) * .6, .08)), .08, .1)
O["pocket"] = mix((filt(noise(.16), 400, 3200) * hump(.16, .4) * .9, 0), (sweep(140, 80, .08) * env(.08, .002, .025) * .8, .10))
d = 1.1; t = T(d); O["reform"] = room(mix((movingband(d, 250, 5200, .5) * (t / d) ** 1.4 * 1.0, 0), (np.sin(2 * np.pi * np.cumsum(120 * 7 ** (t / d)) / SR) * (t / d) * .4, 0), *[(sweep(R.uniform(200, 380), R.uniform(500, 900), .06) * env(.06, .003, .02) * .5, R.uniform(.05, 1.0)) for _ in range(16)]), .4, .25)
# the hero's stomach
def throat(f0, d, shape):      # a rough buzzing throat through an open mouth
    t = T(d); f = np.interp(t / d, [0, .3, 1], [f0 * .8, f0, f0 * .7]) * (1 + .06 * filt(noise(d), None, 30) / .03 * .02) * (1 + .10 * np.sin(2 * np.pi * 27 * t)); s = 2 * ((np.cumsum(f) / SR) % 1) - 1
    s = s * (1 + .5 * np.sign(np.sin(np.pi * np.cumsum(f) / SR))) + noise(d) * .12
    return sum(filt(s, c * .8, c * 1.25) * g for c, g in shape)
def bubbles(d, n, lo=180, hi=900):
    y = np.zeros(int(SR * d) + SR // 4)
    for _ in range(n): f = R.uniform(lo, hi); b = sweep(f, f * R.uniform(1.4, 2.4), .035) * env(.035, .004, .012); i = R.integers(0, int(SR * d)); y[i:i + len(b)] += b * R.uniform(.3, 1)
    return y[:int(SR * d)]
O["heave"] = mix((throat(78, .24, [(330, 1.0), (760, .5)]) * hump(.24, .7, 1.2) * 1.3, 0), (sweep(120, 260, .07) * env(.07, .005, .03) * .6, .16))
d = .95; O["puke"] = room(drive(mix((throat(96, d, [(520, 1.0), (980, .8), (2300, .25)]) * np.minimum(T(d) / .03, 1) * np.clip((d - T(d)) / .35, 0, 1) * 1.1, 0), (filt(noise(d), 250, 2600) * (.55 + .45 * filt(noise(d), None, 24) / .03 * .3) * np.minimum(T(d) / .04, 1) * np.clip((d - T(d)) / .3, 0, 1) * .55, .02), (bubbles(d, 60) * .7, .03)), 1.3), .2, .12)
O["splat"] = mix((filt(noise(.16), 160, 1500) * env(.16, .002, .035) * 1.2, 0), (sweep(260, 70, .10) * env(.10, .002, .03) * .8, 0), (bubbles(.14, 9, 250, 1100) * .7, .02))
O["slip"] = mix((filt(noise(.12), 500, 2600) * hump(.12, .3) * .7, 0), (sweep(420, 1500, .34, .8) * hump(.34, .5, .8) * .55, .03))
LOUD = {"heave": .5, "puke": .62, "splat": .55, "slip": .5, "step": .30, "land": .45, "dash": .45, "whoosh_s": .32, "whoosh_m": .45, "whoosh_h": .62, "jump": .42, "djump": .48, "dodge": .45, "roll": .45, "hit_l": .68, "hit_m": .82, "hit_h": .97, "ko": .98, "quake": .95, "gun": .9, "charge": .42, "smash_charge": .38, "click": .6, "neck": .95, "strap": .4, "pocket": .5, "hoop": .5, "slide": .4, "ledge": .5, "count": .6, "boot": .6, "bite": .6, "fall_out": .5}
os.makedirs(sys.argv[1], exist_ok=True); tot = 0
for n, x in O.items():
    x = x[:int(np.nonzero(np.abs(x) > 1e-3 * np.abs(x).max())[0][-1]) + 1]; x = filt(x, 28); f = min(len(x) // 4, 400); x[-f:] *= np.linspace(1, 0, f); x = x / np.abs(x).max() * LOUD.get(n, .75)
    p = f"{sys.argv[1]}/{n}.ogg"; sf.write(p, x.astype(np.float32), SR, format="OGG", subtype="VORBIS"); tot += os.path.getsize(p); y, _ = sf.read(p); print(f"{n} {len(x)/SR:.2f}s rms {20*np.log10(np.sqrt((x**2).mean())):.0f} peak {np.abs(y).max():.2f}", end=" | ")
print("\n", len(O), "files", tot // 1024, "KB")

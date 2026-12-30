"""Jake's own sounds: eating, belching, a belly that slops, boots that get heavier, the gun that squirts, the swell and the burst.
CC0 recordings (tools/jake_fight/rec, credits in CREDITS.md) layered with synthesis; no voice of a real person. name_2, name_3 ... = other takes.
Run: python3 tools/jake_model/sounds.py godot/hula/audio/jake"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../jake_fight"))
import sfxkit as K
from sfxkit import *
K.R = np.random.default_rng(29); O = {}
def fade(x, a=.004, b=.03): x = x.copy(); i, j = int(a * SR), int(b * SR); x[:i] *= np.linspace(0, 1, i); x[-j:] *= np.linspace(1, 0, j) ** 1.5; return x
def cut(n, k, t0, d): x = rec(n, k); return fade(x[int(t0 * SR):int((t0 + d) * SR)])
def low(f0, f1, d, g): return sweep(f0, f1, d, .5) * env(d, .001, d * .35) * g
def many(n, xs):
    for i, x in enumerate(xs): O[n if i == 0 else "%s_%d" % (n, i + 1)] = x
def drip(f, d=.07): return sweep(f, f * 1.9, d, 1.4) * env(d, .004, d * .3)      # one drop, one bubble

# a bite: the crunch, wet lips after it, sauce between the teeth
many("munch", [mix((filt(rec("crunch", k, .30), 160, 6500), 0), (filt(rec("slap_wet", 1.5 + .1 * i, .10), 500, 7000) * .35, .13), (filt(rec("slap_wet", 1.8, .07), 700, 7000) * .22, .27 + .02 * i), (bubbles(.22, 7, 260, 900) * .16, .10)) for i, k in enumerate((.92, 1.06, .84, .98))])
many("chew", [mix((filt(rec("slap_wet", 1.35 + .12 * i, .12), 350, 6000), 0), (filt(cut("crunch", .8, .10 + .06 * i, .13), 200, 3500) * .5, .03), (drip(300 + 60 * i) * .12, .05)) for i in range(3)])
many("gulp", [mix((sweep(210 * k, 90 * k, .11) * hump(.11, .4, 1.2) * .9, 0), (filt(noise(.05), 300, 1400) * env(.05, .002, .012) * .5, .015), (sweep(130 * k, 330 * k, .09, 1.6) * hump(.09, .55, 1.4) * .7, .10), (drip(420 * k, .05) * .25, .19)) for k in (1.0, .88)])
# a belch: gas through a slack throat, its pitch falling, the mouth opening on it and closing again
def belch(f0, d, wet, hold=.55):
    t = T(d); u = t / d; f = f0 * np.interp(u, [0, .12, hold, 1], [.72, 1.12, 1.0, .58]) * (1 + .05 * filt(noise(d), None, 14) * 12) * (1 + .13 * np.sign(np.sin(2 * np.pi * (19 + 7 * np.sin(5 * t)) * t)) * .5)
    ph = np.cumsum(f) / SR; s = np.abs(np.sin(np.pi * ph)) ** .35 * np.sign(np.sin(np.pi * ph)) + .45 * (2 * (ph % 1) - 1); s = s * (1 + .30 * filt(noise(d), None, 60) * 8) + noise(d) * .10; y = np.zeros_like(s)
    for c0, c1, g in ((430, 330, 1.0), (980, 720, .55), (2300, 1900, .16)):      # the mouth: three resonances sliding as it opens and shuts
        a, b = filt(filt(s, c0 * .8, c0 * 1.25), None, 5000), filt(filt(s, c1 * .8, c1 * 1.25), None, 5000); m = np.clip((u - .35) / .5, 0, 1); y += (a * (1 - m) + b * m) * g
    y = drive(y / np.abs(y).max(), 1.6) * np.interp(u, [0, .05, .2, .8, 1], [0, .8, 1, .75, 0]); return room(mix((y, 0), (bubbles(d, int(16 * wet), 160, 480) * .22 * wet, .03), (fade(rec("retch_2", .62)) * .30, 0), (drip(180, .08) * .35, d - .03)), .22, .10)
many("burp", [belch(64, .62, .6), belch(54, .95, 1.0), belch(76, .38, .4, .4)])
# chili going round in the gut
many("slosh", [mix((filt(cut("gurgle", .62 + .06 * i, .12 + .30 * i, .52), 70, 1500), 0), (sweep(95, 150, .20, 1.3) * hump(.20, .5) * .5, .06), (sweep(140, 85, .24) * hump(.24, .4) * .45, .24), (bubbles(.45, 10, 130, 420) * .40, .04)) for i in range(3)])
many("rumble", [mix((filt(rec("gurgle", .46), 50, 700), 0), (np.sin(2 * np.pi * np.cumsum(46 + 14 * np.sin(2 * np.pi * 2.3 * T(1.6))) / SR) * hump(1.6, .4, 1.2) * .5, 0), (bubbles(1.6, 26, 90, 300) * .5, .1))])
# his boots, and the weight that comes on top as he fills up
many("step", [mix((rec("step_1", k), 0), (rec("boots", 1.05 * k, .16) * .45, .004)) for k in (1.0, 1.1, .92)])
many("stomp", [mix((rec("boots", .72 * k), 0), (rec("land", .7 * k) * .7, 0), (low(86 * k, 36, .30, 1.0), 0), (filt(rec("slap_wet", .7 * k, .22), 90, 900) * .5, .05)) for k in (1.0, .9)])
many("rustle", [rec("jacket_1", 1.0), rec("jacket_2", 1.1, .3)])
many("land", [mix((rec("body", .85), 0), (rec("boots", .8) * .6, 0), (low(80, 34, .34, .8), 0), (O["slosh"] * .55, .07)), mix((rec("body_2", .9), 0), (rec("boots", .75) * .6, 0), (low(74, 32, .36, .8), 0), (O["slosh_2"] * .55, .07))])
# the belly as a weapon: a drum of wobbling fat
def wobble(f, d): t = T(d); return np.sin(2 * np.pi * np.cumsum(f * (1 + .55 * np.exp(-t / .09) * np.cos(2 * np.pi * 11 * t))) / SR) * env(d, .002, d * .30)
many("belly", [mix((rec("slap_wet", .72 * k, .30), 0), (rec("punch_m1", .75 * k) * .6, 0), (wobble(78 * k, .50) * 1.1, .004), (O["slosh"] * .35, .05)) for k in (1.0, .9)])
# he aims: the hammer back, then a whine that climbs for as long as the beam blinks (.88 s) - the warning to change lane
d = .88; t = T(d); O["aim"] = mix((rec("holster", 1.25, .26) * .9, 0), ((np.sin(2 * np.pi * np.cumsum(520 * 2.4 ** (t / d)) / SR) + .35 * np.sin(4 * np.pi * np.cumsum(520 * 2.4 ** (t / d)) / SR)) * (np.sin(2 * np.pi * np.cumsum(7 + 13 * t / d) / SR) > -.1) * np.minimum(t / .08, 1) * np.minimum((d - t) / .015, 1) * (.35 + .65 * t / d) * .28, 0))
many("squirt", [mix((rec("gun", 1.15 * k, .30) * .55, 0), (filt(rec("gush", 1.5 * k, .34), 250, 7000) * .9, .01), (sweep(900 * k, 260, .13) * env(.13, .002, .045) * .5, 0), (rec("splat_%d" % (i + 1), 1.1) * .45, .05), (low(130, 45, .18, .6), 0)) for i, k in enumerate((1.0, .92))])
many("splash", [mix((rec("splat_%d" % (i + 1), .85), 0), (rec("punch_m2", .9) * .6, 0), (filt(rec("gush", 1.3, .30), 300, 6000) * .4, .03), (low(110, 48, .2, .5), 0), (bubbles(.3, 9, 220, 800) * .25, .06)) for i in range(2)])
# the last seconds: skin and shirt stretching like a balloon, the gut boiling, everything climbing until it goes (2.55 s, ends at the burst)
d = 2.55; t = T(d); u = t / d; creak = np.zeros(len(t) + SR); at = 0.0
while at < d - .05: k = at / d; f = 170 * 3.1 ** k * R.uniform(.9, 1.1); w = R.uniform(.05, .11) * (1.2 - .5 * k); g = filt(chip(f, w, .3), f * .9, f * 7) * hump(w, .4, .8); i = int(at * SR); creak[i:i + len(g)] += g * (.35 + .65 * k); at += w * R.uniform(.55, 1.3) * (1.6 - .9 * k)
O["swell"] = mix((creak[:len(t)] * .55, 0), (filt(np.resize(np.r_[rec("gurgle", .8), rec("gurgle", .9), rec("gurgle", 1.0)], len(t)), 80, 2600) * (.3 + .7 * u) * .9, 0), (np.sin(2 * np.pi * np.cumsum(48 * 3.4 ** u) / SR) * u * .55, 0), (bubbles(d, 80, 140, 700) * u * .55, 0)) ; O["swell"][int(d * SR):] = 0
# and the burst: skin first, then everything that was in it, then what comes down again
rain = [(rec("splat_%d" % R.integers(1, 4), R.uniform(.75, 1.35)) * R.uniform(.12, .42) * (1 - i / 34), .22 + 2.0 * (i / 22) ** .9 + R.uniform(0, .05)) for i in range(22)]
O["burst"] = room(mix((rec("smack_2", .7) * .8, 0), (rec("boom_1", .95), .004), (rec("boom_3", .8) * .5, 0), (low(120, 28, .7, .9), 0), (rec("gush", .8) * .8, .04), (rec("splat_1", .6) * .9, .02), (rec("splat_3", .7) * .8, .10), *rain), .6, .18)
LOUD = {"munch": .72, "chew": .5, "gulp": .55, "burp": .85, "slosh": .7, "rumble": .75, "step": .5, "stomp": .85, "rustle": .5, "land": .85, "belly": .92, "aim": .6, "squirt": .88, "splash": .88, "swell": .85, "burst": .98}
if __name__ == "__main__":
    os.makedirs(sys.argv[1], exist_ok=True); tot = 0; print("%-10s %5s %5s %5s %6s" % ("name", "s", "rms", "crest", "centre"))
    base = lambda n: n[:-2] if n[-2] == "_" and n[-1].isdigit() else n; ref = {}
    for n in O:
        x = filt(O[n], 30); x = x / np.abs(x).max()
        for _ in range(5):      # one click far above the rest only makes the rest too quiet
            if np.sqrt((x ** 2).mean()) > .12: break
            x = np.tanh(x * 1.4); x /= np.abs(x).max()
        x = x[:int(np.nonzero(np.abs(x) > 2e-3)[0][-1]) + 1]; O[n] = fade(x, .001, min(.03, len(x) / SR / 4)); ref.setdefault(base(n), []).append(np.sqrt((x ** 2).mean()))
    for n, x in O.items():
        r = np.sqrt((x ** 2).mean()); x = x * LOUD[base(n)] * (min(ref[base(n)]) / r) ** .7; p = "%s/%s.ogg" % (sys.argv[1], n); sf.write(p, x.astype(np.float32), SR, format="OGG", subtype="VORBIS"); tot += os.path.getsize(p); r = np.sqrt((x ** 2).mean()); S_ = np.abs(np.fft.rfft(x)) ** 2; print("%-10s %5.2f %5.1f %5.1f %6.0f" % (n, len(x) / SR, 20 * np.log10(r), 20 * np.log10(np.abs(x).max() / r), (S_ * np.fft.rfftfreq(len(x), 1 / SR)).sum() / S_.sum()))
    print(len(O), "files", tot // 1024, "KB")

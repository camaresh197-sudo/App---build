"""Cuts the recordings used by build_sfx.py out of the CC0 originals (freesound.org ids below) into rec/*.flac.
Run: python3 tools/jake_fight/cut_rec.py FOLDER   (FOLDER holds the originals as <anything>_<id>.mp3). Only needed to change a cut."""
import sys, os, glob, numpy as np, soundfile as sf, librosa
SR = 44100
# name: (freesound id, where to start looking (s), longest length (s)); the cut starts at the first sound after that
REC = {
 "retch_1": (446001, .70, .20), "retch_2": (232540, 4.60, .25), "vomit_1": (587160, .28, 1.95), "vomit_2": (528790, 2.40, 1.35), "gush": (530062, .36, .95), "gurgle": (845166, .85, 1.1),
 "punch_l1": (753427, .45, .25), "punch_l2": (753427, 1.25, .25), "punch_l3": (753427, 7.60, .25), "punch_m1": (460509, .34, .40), "punch_m2": (460509, 1.62, .42), "punch_m3": (460509, 2.93, .20),
 "kick_1": (586841, .50, .55), "kick_2": (586841, 4.50, .55), "kick_3": (586841, 8.50, .55), "smack_1": (665239, .68, .40), "smack_2": (665239, 2.90, .40), "smack_3": (665239, 7.85, .40),
 "swing_s1": (728719, .08, .20), "swing_s2": (728719, .85, .20), "swing_s3": (728719, 3.28, .20), "swing_m1": (683101, .15, .25), "swing_m2": (728719, 5.15, .24), "swing_m3": (420670, .0, .35), "swing_h1": (514162, .0, .60), "swing_h2": (367182, .0, .60), "air": (733890, .0, .40),
 "jacket_1": (494797, .0, .40), "jacket_2": (609569, .0, .40), "tumble": (872226, .0, .60), "grip": (669670, .80, .40), "leather": (719963, .33, .25),
 "land": (422419, .20, .30), "boots": (172960, .0, .45), "body": (276600, .17, .50), "body_2": (675927, 4.25, .60), "step_1": (390764, .0, .22), "step_2": (792768, .0, .13),
 "shield": (370203, .0, .60), "glass": (825803, .0, 1.2), "gun": (683186, .0, .75), "holster": (688765, .0, .60), "splat_1": (551449, .27, .26), "splat_2": (551449, 2.80, .28), "splat_3": (551449, 5.48, .26), "slap_wet": (495118, .0, .50),
 "squeak": (187343, .0, .40), "skid": (641386, .05, .45), "crunch": (250106, .0, .60), "boom_1": (754420, .0, 1.9), "boom_2": (754423, .0, 1.9), "boom_3": (754421, .0, 1.6), "drum": (490769, .0, .30)}
if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rec"); os.makedirs(out, exist_ok=True); cache = {}
    for n, (i, t, d) in REC.items():
        if i not in cache: cache[i] = librosa.load(glob.glob(f"{sys.argv[1]}/*_{i}.mp3")[0], sr=SR, mono=True)[0]
        y = cache[i][int(t * SR):]; e = np.abs(y); near = e[:int((d + .6) * SR)]; k = int(np.argmax(near > .12 * near.max())); k = max(k - int(.004 * SR), 0)
        c = y[k:k + int(d * SR)].copy(); c[:88] *= np.linspace(0, 1, 88); f = min(len(c) // 3, int(.06 * SR)); c[-f:] *= np.linspace(1, 0, f) ** 1.5; c /= np.abs(c).max() / .9
        sf.write(f"{out}/{n}.flac", c, SR, subtype="PCM_16"); print(f"{n} at {t + k / SR:.2f}s {len(c) / SR:.2f}s", end=" | ")

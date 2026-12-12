#!/usr/bin/env python3
"""lipsync_patrick.py: mouth and face tracks for Patrick's sung lines (Wren v36, 2026-12-09).

Patrick sings A4, A6, C0, C2, C4, C6, D2 and the chorus's E0, E1 (Piper lines, CLAUDE.md > Audio); Jeff has the
rest. Word times follow the render's own beat rule (tools/piper_sing.py sing_clip, grid mode; the user chose this
over guessing a voice model, the patrick Piper voice is not in the repo, bank W241): each word's first phoneme starts
on its beat (0.15 s lead-in + data_word_timing.json onset, else one word per 0.42 s beat), the word fills 93% of its
span (85% under 0.3 s), and the last word holds to beat 7.6. Inside a word the phones keep speech-like proportions
(vowel 2.6, diphthong half 1.5, consonant 1.0, stop 0.8) as Piper's alignment does, stretched as a whole. Phones,
the five shapes (open, wide, round, closed, fv), loudness gating and coarticulation come from tools/boss_jeff/lipsync.py.
The shipped clips do not follow today's beat rule exactly (they were rendered under an older piper_sing.py: a shift
plus a 0.78-0.98x time scale fits them far better), so the beat-rule layout is then aligned to each clip's own
loudness with a banded dynamic time warp (monotonic: words keep their order, and move at most WARP_BAND frames). The face is Patrick's own: a mood per line, looks on particular words, blinks on a jittered
clock, and his derp (cross-eyed, tongue out) on a few words.
Writes godot/hula/data/data_patrick_lipsync.json: 30 fps frames from the start of the clip file, one row per frame
of blend-shape weights in 'shapes' order for tools/boss_starfish/model/patrick.glb.

Run:  python3 tools/boss_starfish/lipsync_patrick.py [--clips A4,E0] [--check]
      --check: compare the old even layout and the beat rule against each clip's loudness (no file written)
"""
import json, os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "boss_jeff"))
import lipsync as jl                                   # Jeff's mouth pipeline, reused as-is

OUT = os.path.join(jl.HULA, "data", "data_patrick_lipsync.json")
# Patrick keeps the five mouth shapes of patrick.glb (open, wide, round, closed, fv): Jeff's tool went to seven visemes
# in v39 (tools/boss_jeff/lipsync.py), so his old phone table lives here now
P_SHAPES = ["open", "wide", "round", "closed", "fv"]
P_VIS = {
    "m": (0, 0, 0, 1, 0), "b": (0, 0, 0, 1, 0), "p": (0, 0, 0, 1, 0),
    "f": (0, 0, 0, 0, 1), "v": (0, 0, 0, 0, 1),
    "w": (0.1, 0, 0.9, 0, 0),
    "u": (0.25, 0, 0.8, 0, 0), "ʊ": (0.2, 0, 0.75, 0, 0), "o": (0.5, 0, 0.6, 0, 0),
    "ɔ": (0.6, 0, 0.5, 0, 0), "ɒ": (0.7, 0, 0.4, 0, 0),
    "ɑ": (1.0, 0, 0, 0, 0), "a": (1.0, 0.1, 0, 0, 0), "æ": (0.75, 0.4, 0, 0, 0),
    "ʌ": (0.6, 0.1, 0, 0, 0), "ə": (0.4, 0.1, 0, 0, 0), "ɚ": (0.35, 0, 0.3, 0, 0),
    "ɛ": (0.55, 0.5, 0, 0, 0), "e": (0.5, 0.55, 0, 0, 0),
    "ɪ": (0.25, 0.75, 0, 0, 0), "i": (0.2, 0.85, 0, 0, 0),
    "ʃ": (0.15, 0.2, 0.55, 0, 0), "ʒ": (0.15, 0.2, 0.55, 0, 0), "tʃ": (0.15, 0.2, 0.5, 0, 0), "dʒ": (0.15, 0.2, 0.5, 0, 0),
    "ɹ": (0.15, 0, 0.35, 0, 0), "r": (0.15, 0, 0.35, 0, 0),
}
P_CONS = (0.15, 0.3, 0, 0, 0)        # s z t d n l θ ð k g ŋ j h: teeth nearly together
CLIPS = ["A4", "A6", "C0", "C2", "D2", "E0", "E1"]        # song order (C4, C6 are Jeff's since v39: the m9 voice)
FACE = ["blink", "look_left", "look_right", "look_up", "look_down", "smile", "frown", "surprised", "tongue_out", "derp"]

MOOD = {"happy": {"smile": 0.35}, "smug": {"smile": 0.55, "look_left": 0.25},
        "shock": {"surprised": 0.45, "frown": 0.2}, "sorry": {"frown": 0.45, "look_down": 0.3}}
LINE_MOOD = {"A4": "happy", "A6": "happy", "C0": "smug", "C2": "smug", "C4": "smug", "C6": "sorry",
             "D2": "shock", "E0": "happy", "E1": "shock"}
WORD_LOOK = {"jeff": {"smile": 0.7}, "gay": {"smile": 1.0, "look_up": 0.4}, "proud": {"smile": 0.8, "surprised": 0.3},
             "mom": {"look_left": 0.8, "smile": 0.5}, "baked": {"derp": 1.0, "smile": 0.3},
             "date": {"smile": 0.8, "look_up": 0.5}, "shame": {"frown": 0.9, "look_down": 0.8, "smile": 0.0},
             "straight": {"derp": 0.8, "frown": 0.3}, "deep": {"surprised": 0.9}, "ass": {"derp": 0.7, "surprised": 0.4},
             "shit": {"surprised": 1.0, "frown": 0.5, "smile": 0.0}, "pants": {"look_down": 1.0, "surprised": 0.6}}
BLINK_EVERY = 2.1       # seconds between blinks, jittered per clip
BLINK_LEN = 0.12

jl.EXTRA_IPA.update({"jake's": "dʒeɪks", "jakes": "dʒeɪks", "mom": "mɑm", "plays": "pleɪz", "with": "wɪð", "all": "ɔl",
                     "day": "deɪ", "make": "meɪk", "feel": "fil", "proud": "pɹaʊd", "gay": "ɡeɪ", "baked": "beɪkt",
                     "wants": "wɑnts", "bate": "beɪt", "has": "hæz", "done": "dʌn", "that": "ðæt", "most": "moʊst",
                     "the": "ðə", "he'll": "hil", "on": "ɑn", "their": "ðɛɹ", "next": "nɛkst", "date": "deɪt",
                     "what": "wʌt", "a": "ə", "shame": "ʃeɪm", "hes": "hiz", "so": "soʊ", "straight": "stɹeɪt",
                     "stuck": "stʌk", "deep": "dip", "in": "ɪn", "ass": "æs", "is": "ɪz", "jeff": "dʒɛf",
                     "jake": "dʒeɪk", "he": "hi", "to": "tu", "wants": "wɑnts", "next": "nɛkst"})


STEP = 0.105                 # victory step (sound.gd); 4 steps a beat
BEAT = 4 * STEP
HOLD_BEATS = 7.6             # CHORUS_GRID hold_to for all of Patrick's lines
W_VOWEL, W_DIPH, W_CONS, W_STOP = 2.6, 1.5, 1.0, 0.8
STOPS = set("pbtdkgɡ")


def beat_times(clip, words, timing):
    """(start, end) per word by the render's beat rule"""
    on = timing.get(clip, {}).get("onsets")
    if on and len(on) == len(words):
        st, src = [jl.LEAD + float(o) for o in on], "beat rule, onsets"
    else:
        st, src = [jl.LEAD + k * BEAT for k in range(len(words))], "beat rule, grid"
    hold_end = jl.LEAD + HOLD_BEATS * BEAT
    out = []
    for k, s in enumerate(st):
        e = st[k + 1] if k + 1 < len(st) else max(hold_end, s + BEAT)
        out.append((s, s + (0.93 if e - s >= 0.3 else 0.85) * (e - s)))
    return out, src


def layout(words, times, n, table):
    """phone targets per frame: each word's phones share its span in speech proportions"""
    tgt = np.zeros((n, 5))
    for w, (t0, t1) in zip(words, times):
        ph = jl.phones(jl.word_ipa(w, table))
        wts = []
        for i, p in enumerate(ph):
            if p in jl.VOWELS:
                diph = (i + 1 < len(ph) and ph[i + 1] in jl.VOWELS) or (i > 0 and ph[i - 1] in jl.VOWELS)
                wts.append(W_DIPH if diph else W_VOWEL)
            else:
                wts.append(W_STOP if p in STOPS else W_CONS)
        t, tot = t0, sum(wts)
        for p, wt in zip(ph, wts):
            L = (t1 - t0) * wt / tot
            v = np.array(P_VIS.get(p, P_CONS), float)
            for f in range(int(t * jl.FPS), min(n, int((t + L) * jl.FPS) + 1)): tgt[f] = v
            t += L
    return tgt


def finish(tgt, env):
    """loudness gating and coarticulation, as tools/boss_jeff/lipsync.py track() does"""
    n = len(tgt)
    tgt = tgt.copy()
    e = np.interp(np.arange(n), np.arange(len(env)), env)
    tgt[:, 0] *= 0.45 + 0.55 * e
    tgt[e < 0.06] = 0.0
    a = 1 - np.exp(-1.0 / (jl.FPS * 0.035))
    fwd = tgt.copy()
    for f in range(1, n): fwd[f] = fwd[f - 1] + a * (tgt[f] - fwd[f - 1])
    bwd = tgt.copy()
    for f in range(n - 2, -1, -1): bwd[f] = bwd[f + 1] + a * (tgt[f] - bwd[f + 1])
    return np.clip(np.maximum(fwd, bwd) * 0.5 + (fwd + bwd) * 0.25, 0, 1)


def openness(fr):
    return fr[:, 0] + 0.5 * fr[:, 1] + 0.6 * fr[:, 2] - 0.5 * fr[:, 3]


def fit(mouth, env):
    """(lag in frames the mouth must move earlier to best match the loudness, correlation at lag 0)"""
    n = min(len(mouth), len(env))
    m, e = mouth[:n] - mouth[:n].mean(), env[:n] - env[:n].mean()
    lag = max(range(-9, 10), key=lambda L: float(np.dot(np.roll(m, -L), e)))
    return lag, float(np.corrcoef(m, e)[0, 1])


WARP_BAND = 15               # frames (0.5 s) a word may move from the beat rule
WARP_STEP = 0.15             # cost of a non-diagonal step: keeps the warp smooth


def warp_times(words, times, env, n, table):
    """align the beat-rule layout to the clip's loudness; returns the warped (start, end) per word"""
    model = openness(finish(layout(words, times, n, table), np.ones(len(env))))
    m = len(env)
    z = lambda x: (x - x.mean()) / (x.std() + 1e-9)
    a, b = z(model[:m]), z(env[:min(m, n)])
    n2, m2 = len(a), len(b)
    D = np.full((n2 + 1, m2 + 1), np.inf); D[0, 0] = 0.0
    for i in range(1, n2 + 1):
        for j in range(max(1, i - WARP_BAND), min(m2, i + WARP_BAND) + 1):
            c = (a[i - 1] - b[j - 1]) ** 2
            D[i, j] = c + min(D[i - 1, j - 1], D[i - 1, j] + WARP_STEP, D[i, j - 1] + WARP_STEP)
    i, j, path = n2, m2, []
    while i > 0 and j > 0:
        path.append((i - 1, j - 1))
        k = int(np.argmin([D[i - 1, j - 1], D[i - 1, j] + WARP_STEP, D[i, j - 1] + WARP_STEP]))
        i, j = (i - 1, j - 1) if k == 0 else ((i - 1, j) if k == 1 else (i, j - 1))
    path.reverse()
    src = np.array([p[0] for p in path], float); dst = np.array([p[1] for p in path], float)
    to_audio = lambda t: float(np.interp(t * jl.FPS, src, dst)) / jl.FPS
    return [(to_audio(s), to_audio(e)) for s, e in times]


def face_track(clip, words, times, n):
    base = np.array([MOOD[LINE_MOOD.get(clip, "happy")].get(k, 0.0) for k in FACE])
    tgt = np.tile(base, (n, 1))
    for w, (t0, t1) in zip(words, times):
        look = WORD_LOOK.get(w.lower().strip("'"))
        if not look: continue
        for f in range(max(0, int((t0 - 0.08) * jl.FPS)), min(n, int((t1 + 0.25) * jl.FPS))):
            for k, v in look.items(): tgt[f, FACE.index(k)] = v
    a = 1 - np.exp(-1.0 / (jl.FPS * 0.08))                   # faces move slower than lips
    out = tgt.copy()
    for f in range(1, n): out[f] = out[f - 1] + a * (tgt[f] - out[f - 1])
    rng = np.random.default_rng(sum(map(ord, clip)))          # same blinks every run
    t = rng.uniform(0.4, 1.2)
    bl, dp = FACE.index("blink"), FACE.index("derp")
    while t < n / jl.FPS:
        f0 = int(t * jl.FPS)
        if out[min(f0, n - 1), dp] < 0.3:                     # no blink mid-derp: the droopy lid is the joke
            for f in range(f0, min(n, int((t + BLINK_LEN) * jl.FPS) + 1)): out[f, bl] = 1.0
        t += BLINK_EVERY * rng.uniform(0.7, 1.3)
    return np.clip(out, 0, 1)


def main():
    args = sys.argv[1:]
    clips = args[args.index("--clips") + 1].split(",") if "--clips" in args else CLIPS
    bad = set(clips) - set(CLIPS)
    if bad: sys.exit("not Patrick's lines: %s" % ", ".join(sorted(bad)))
    check = "--check" in args
    data_dir = os.path.join(jl.HULA, "data")
    lyrics = json.load(open(os.path.join(data_dir, "data_lyrics.json")))["victory_vocals"]
    table = json.load(open(os.path.join(data_dir, "data_phonics.json")))["words"]
    timing = json.load(open(os.path.join(data_dir, "data_word_timing.json")))["lines"]
    vox = json.load(open(os.path.join(data_dir, "data_vox.json")))
    import whisper as _w                                      # only for its ffmpeg audio loader
    data = json.load(open(OUT)) if os.path.exists(OUT) else {}
    data.update({"_note": "Patrick's mouth and face tracks for his sung lines (tools/boss_starfish/lipsync_patrick.py). Frames at fps "
                          "from the start of the clip file; each row is the blend-shape weights in 'shapes' order for patrick.glb.",
                 "fps": jl.FPS, "shapes": P_SHAPES + FACE})
    data.setdefault("clips", {})
    for c in list(data["clips"]):                # drop lines that are not Patrick's any more (boss.gd loads his file after Jeff's)
        if c not in CLIPS: del data["clips"][c]
    stats = []
    wmodel = _w.load_model("base.en") if check else None
    for c in clips:
        audio = _w.load_audio(os.path.join(jl.HULA, "audio", "vox", vox[c][0] + ".ogg"))
        env = jl.envelope(audio)
        words = re.findall(r"[A-Za-z']+", lyrics[c])
        n = int(len(audio) / jl.SR * jl.FPS) + 1
        beat, src = beat_times(c, words, timing)
        times = warp_times(words, beat, env, n, table)
        src += ", warped to the audio"
        if check:                                              # timing only: no loudness gating on either side
            ones = np.ones(len(env))
            old_t, _ = jl.word_times(c, words, audio, env, False, None, timing)
            old = fit(openness(jl.track(words, old_t, ones, len(audio) / jl.SR, table)), env)
            rule = fit(openness(finish(layout(words, beat, n, table), ones)), env)
            new = fit(openness(finish(layout(words, times, n, table), ones)), env)
            # independent check: Whisper's word starts (drifts up to ~0.3 s; its first word always reads 0.00, so skip it)
            res = wmodel.transcribe(audio, language="en", word_timestamps=True, fp16=False,
                                    initial_prompt=" ".join(words), condition_on_previous_text=False)
            ww = [w["start"] for sg in res["segments"] for w in sg.get("words", [])][:len(words)]
            k = min(len(ww), len(words))
            err = lambda tt: float(np.mean([abs(tt[i][0] - ww[i]) for i in range(1, k)])) if k > 1 else float("nan")
            print("%-3s old %+d fr %.2f | beat rule %+d fr %.2f | warped %+d fr %.2f | word starts vs Whisper: old %.2f s, rule %.2f s, warped %.2f s"
                  % (c, old[0], old[1], rule[0], rule[1], new[0], new[1], err(old_t), err(beat), err(times)))
            stats.append((old, rule, new, (err(old_t), err(beat), err(times))))
            continue
        fr = finish(layout(words, times, n, table), env)
        fr = np.concatenate([fr, face_track(c, words, times, len(fr))], axis=1)
        data["clips"][c] = {"text": lyrics[c], "timing": src,
                            "words": [[w, round(a, 3), round(b, 3)] for w, (a, b) in zip(words, times)],
                            "frames": [[round(float(x), 2) for x in row] for row in fr]}
        print("%-4s %-16s %3d frames  first word @%.2f, last word ends %.2f" % (c, src, len(fr), times[0][0], times[-1][1]))
    if check:
        cols = [np.array([s[i] for s in stats]) for i in range(4)]
        print("MEAN lag/corr  old %+.1f/%.2f  rule %+.1f/%.2f  warped %+.1f/%.2f  | Whisper word-start error old %.2f s, rule %.2f s, warped %.2f s"
              % (cols[0][:, 0].mean(), cols[0][:, 1].mean(), cols[1][:, 0].mean(), cols[1][:, 1].mean(),
                 cols[2][:, 0].mean(), cols[2][:, 1].mean(), *np.nanmean(cols[3], axis=0)))
        return
    with open(OUT, "w") as fh:
        json.dump(data, fh, separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    main()

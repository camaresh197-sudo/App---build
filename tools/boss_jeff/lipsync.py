#!/usr/bin/env python3
"""lipsync.py: mouth-shape tracks for Jeff's sung lines (Wren v35, 2026-12-09).

Jeff mouths only the lines he sings: his verse lines and his chorus lines (user: "Only the words he sings are
needed", "Don't skip the chorus", then "You have him singing Patrick's lines too": E0 and E1 are Patrick's).
For each clip it:
  1. times each lyric word as the clips were rendered: one word every 0.42 s from the 0.15 s lead-in
     (tools/scratch/soulx/make_meta.py GRID=1; data_word_timing.json onsets where the line has them; the E lines
     keep the same pace, bank W227). --whisper times them from the audio instead (Whisper's word times
     drift by up to 0.3 s on these sung clips, and its first word always starts at 0.00),
  2. splits each word into phones from its IPA (data_phonics.json, with a small table for words it lacks),
     consonants short and the vowel holding the note,
  3. turns phones into weights for the seven viseme shape keys on jeff_boss.glb (v39: AI, E, O, U, MBP, FV, LN;
     they were five: open, wide, round, closed, fv),
     opens the mouth with the clip's loudness and closes it in silence, and smooths it (coarticulation).
Writes godot/hula/data/data_jeff_lipsync.json: 30 fps frames from the start of the clip file (the clip's
own lead-in included), one [AI, E, O, U, MBP, FV, LN] + face-expression row per frame.

Run:  python3 tools/boss_jeff/lipsync.py [--clips A0,E2] [--whisper]
"""
import json, os, re, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HULA = os.path.join(ROOT, "godot", "hula")
OUT = os.path.join(HULA, "data", "data_jeff_lipsync.json")
FPS = 30
SR = 16000
SHAPES = ["AI", "E", "O", "U", "MBP", "FV", "LN"]   # Jeff_face's visemes (tools/boss_jeff/build_jeff.py VISEMES)
FACE = ["smile", "frown", "brow_up_L", "brow_up_R", "brow_angry", "brow_sad", "peek", "blink", "bite", "blush"]
# the performance (user: "add more expression to his face"): a mood for each line, and looks on particular words.
# Proud and sassy by default; sorry for himself in D0/D4 and the finale; spiky on the swears; he peeks over his
# shades with one brow up on the cheeky words.
MOOD = {"proud": {"smile": 0.6, "brow_up_L": 0.25, "brow_up_R": 0.25},
        "sad": {"frown": 0.6, "brow_sad": 0.9},
        "spite": {"brow_angry": 0.7, "frown": 0.2},
        # user: "He should look horny when talking about Jake": shades half down over heavy lids, blushing, sly smile
        "horny": {"smile": 0.55, "peek": 0.55, "blink": 0.5, "blush": 1.0, "brow_up_L": 0.4, "brow_up_R": 0.4}}
JAKE = {"jake", "jake's", "jakes"}        # from the first Jake word to the end of the line he is "horny"
LINE_MOOD = {"A0": "proud", "A2": "proud", "E2": "proud", "E3": "proud", "D0": "sad", "D4": "sad", "D6": "spite", "E3fin": "sad", "C4": "proud", "C6": "sad"}
WORD_LOOK = {"gay": {"smile": 1.0, "brow_up_L": 0.8, "brow_up_R": 0.8},
             "jeff": {"smile": 0.9, "brow_up_L": 0.6, "brow_up_R": 0.6},
             "dick": {"smile": 0.8, "brow_up_R": 1.0, "peek": 1.0, "frown": 0.0, "brow_sad": 0.0},
             "fuck": {"brow_angry": 1.0, "smile": 0.0},
             "fucking": {"brow_angry": 1.0, "frown": 0.4},
             "retard": {"brow_angry": 1.0, "frown": 0.5},
             "woah": {"brow_sad": 1.0, "frown": 0.8},
             "dead": {"brow_sad": 1.0, "frown": 0.9, "peek": 1.0, "blink": 1.0}}
BLINK_EVERY = 1.9     # seconds between blinks (seen only when he peeks over the shades)
# his lines, in song order: verse A0 A2, chorus E2 E3, verse D0 D4 D6, the finale's last line E3fin.
# Patrick sings A4, A6, C0-C6, D2 and the chorus's E0, E1 (CLAUDE.md > Audio): never key Jeff's mouth to those.
CLIPS = ["A0", "A2", "E2", "E3", "C4", "C6", "D0", "D4", "D6", "E3fin"]     # C4, C6: m9 voice since v39 (user)
PATRICK = {"A4", "A6", "C0", "C2", "D2", "E0", "E1"}
GRID = 0.42           # seconds per word on the victory song's word grid
LEAD = 0.15           # the clip starts this long before its first word (data_vox.json)
LAST_END = 3.10       # the last note stops by here in the 3.36 s clips (make_meta.py)

# IPA for lyric words data_phonics.json lacks (General American)
EXTRA_IPA = {"suck": "sʌk", "dick": "dɪk", "fuck": "fʌk", "dead": "dɛd", "from": "fɹʌm", "this": "ðɪs",
             "my": "maɪ", "limp": "lɪmp", "balls": "bɔlz", "oh": "oʊ", "woah": "woʊ", "me": "mi",
             "shit": "ʃɪt", "his": "hɪz", "pants": "pænts", "today": "tədeɪ", "fucking": "fʌkɪŋ",
             "i'd": "aɪd", "off": "ɔf", "any": "ɛni", "hes": "hiz", "straight": "stɹeɪt",
             "won't": "woʊnt", "vinegar": "vɪnɪgɚ", "sandwich": "sæntwɪtʃ", "eat": "it", "a": "ə", "i": "aɪ"}

# phone -> (AI, E, O, U, MBP, FV, LN). v39: U (the tight pucker of oo, w, sh) and LN (the tongue tip up behind the
# teeth: l n t d, and th) split out of round and the consonant default.
VIS = {
    "m": (0, 0, 0, 0, 1, 0, 0), "b": (0, 0, 0, 0, 1, 0, 0), "p": (0, 0, 0, 0, 1, 0, 0),
    "f": (0, 0, 0, 0, 0, 1, 0), "v": (0, 0, 0, 0, 0, 1, 0),
    "w": (0.1, 0, 0, 0.9, 0, 0, 0),
    "u": (0.2, 0, 0.2, 0.8, 0, 0, 0), "ʊ": (0.2, 0, 0.3, 0.65, 0, 0, 0), "o": (0.45, 0, 0.75, 0, 0, 0, 0),
    "ɔ": (0.6, 0, 0.55, 0, 0, 0, 0), "ɒ": (0.7, 0, 0.4, 0, 0, 0, 0),
    "ɑ": (1.0, 0, 0, 0, 0, 0, 0), "a": (1.0, 0.1, 0, 0, 0, 0, 0), "æ": (0.75, 0.4, 0, 0, 0, 0, 0),
    "ʌ": (0.6, 0.1, 0, 0, 0, 0, 0), "ə": (0.4, 0.1, 0, 0, 0, 0, 0), "ɚ": (0.3, 0, 0.3, 0.15, 0, 0, 0),
    "ɛ": (0.55, 0.5, 0, 0, 0, 0, 0), "e": (0.45, 0.6, 0, 0, 0, 0, 0),
    "ɪ": (0.25, 0.75, 0, 0, 0, 0, 0), "i": (0.15, 0.9, 0, 0, 0, 0, 0),
    "ʃ": (0.15, 0.2, 0, 0.5, 0, 0, 0), "ʒ": (0.15, 0.2, 0, 0.5, 0, 0, 0), "tʃ": (0.15, 0.2, 0, 0.45, 0, 0, 0),
    "dʒ": (0.15, 0.2, 0, 0.45, 0, 0, 0),
    "ɹ": (0.15, 0, 0.2, 0.25, 0, 0, 0), "r": (0.15, 0, 0.2, 0.25, 0, 0, 0),
    "l": (0.1, 0, 0, 0, 0, 0, 0.85), "n": (0.1, 0, 0, 0, 0, 0, 0.85), "t": (0.1, 0.1, 0, 0, 0, 0, 0.7),
    "d": (0.1, 0.1, 0, 0, 0, 0, 0.7), "θ": (0.1, 0.2, 0, 0, 0, 0, 0.6), "ð": (0.1, 0.2, 0, 0, 0, 0, 0.6),
}
CONS_DEFAULT = (0.15, 0.3, 0, 0, 0, 0, 0)  # s z k g ŋ j h: teeth nearly together
VOWELS = set("aeiouæɑɒɔəɚɛɪʊʌ")
CONS_LEN = 0.06                              # seconds per consonant


def phones(ipa):
    """IPA string -> list of phones; diphthongs split into two vowel phones, affricates kept whole"""
    s = re.sub(r"[ˈˌː/.\s]", "", ipa)
    out, k = [], 0
    while k < len(s):
        two = s[k:k + 2]
        if two in ("tʃ", "dʒ"): out.append(two); k += 2; continue
        out.append(s[k]); k += 1
    return [p for p in out if p.isalpha() or p in VIS]


def word_ipa(w, table):
    k = w.lower().strip("'")
    if k in EXTRA_IPA: return EXTRA_IPA[k]
    if k in table: return table[k].get("ipa") or table[k].get("pron", "")
    if k.replace("'", "") in table: return table[k.replace("'", "")]["ipa"]
    raise KeyError("no IPA for %r: add it to EXTRA_IPA" % w)


def envelope(audio):
    hop = SR // FPS
    n = len(audio) // hop
    rms = np.array([np.sqrt(np.mean(audio[i * hop:(i + 1) * hop] ** 2)) for i in range(n)])
    peak = np.percentile(rms, 98) or 1.0
    return np.clip(rms / peak, 0, 1)


def word_times(clip, words, audio, env, use_whisper, model, timing):
    dur = len(audio) / SR
    if use_whisper:
        res = model.transcribe(audio, language="en", word_timestamps=True, fp16=False,
                               initial_prompt=" ".join(words), condition_on_previous_text=False)
        ww = [w for seg in res["segments"] for w in seg.get("words", [])]
        norm = lambda x: re.sub(r"[^a-z]", "", x.lower())
        head = ww[:len(words)]
        hits = sum(1 for a, b in zip(head, words) if norm(a["word"]) == norm(b))
        # Whisper often hears the line, then invents words in the tail: keep its timing when the first words match
        if len(head) == len(words) and hits >= (len(words) + 1) // 2:
            st = [w["start"] for w in head]
            if all(b >= a for a, b in zip(st, st[1:])):
                return [(w["start"], w["end"]) for w in head], "whisper %d/%d" % (hits, len(words))
        print("  %s: Whisper heard %d words (%s), lyric has %d: using the grid" % (clip, len(ww), " ".join(w["word"].strip() for w in ww), len(words)))
    on = timing.get(clip, {}).get("onsets")
    if on and len(on) == len(words):
        st = [LEAD + o for o in on]
        src = "data_word_timing"
    else:
        st = [LEAD + k * GRID for k in range(len(words))]
        src = "grid"
    ends = st[1:] + [min(dur, max(LAST_END, st[-1] + GRID))]
    return list(zip(st, ends)), src


def track(words, times, env, dur, table):
    n = int(dur * FPS) + 1
    tgt = np.zeros((n, len(SHAPES)))
    for w, (t0, t1) in zip(words, times):
        ph = phones(word_ipa(w, table))
        nv = sum(1 for p in ph if p in VOWELS) or 1
        nc = len(ph) - nv
        span = max(0.08, t1 - t0)
        cl = min(CONS_LEN, span * 0.4 / max(1, nc))
        vl = (span - cl * nc) / nv
        t = t0
        for p in ph:
            L = vl if p in VOWELS else cl
            v = np.array(VIS.get(p, CONS_DEFAULT), float)
            for f in range(int(t * FPS), min(n, int((t + L) * FPS) + 1)):
                tgt[f] = v
            t += L
    # loudness: vowels open with the voice; silence is a resting mouth
    e = np.interp(np.arange(n), np.arange(len(env)), env)
    tgt[:, 0] *= 0.45 + 0.55 * e
    quiet = e < 0.06
    tgt[quiet] = 0.0
    # coarticulation: smooth forward and backward (the mouth moves a little before the sound)
    a = 1 - np.exp(-1.0 / (FPS * 0.035))
    fwd = tgt.copy()
    for f in range(1, n): fwd[f] = fwd[f - 1] + a * (tgt[f] - fwd[f - 1])
    bwd = tgt.copy()
    for f in range(n - 2, -1, -1): bwd[f] = bwd[f + 1] + a * (tgt[f] - bwd[f + 1])
    out = np.maximum(fwd, bwd) * 0.5 + (fwd + bwd) * 0.25
    return np.clip(out, 0, 1)


def face_track(clip, words, times, n):
    """expression weights per frame: the line's mood, word looks while the word is sung, eased in and out"""
    base = np.array([MOOD[LINE_MOOD.get(clip, "proud")].get(k, 0.0) for k in FACE])
    tgt = np.tile(base, (n, 1))
    jw = [(t0, t1) for w, (t0, t1) in zip(words, times) if w.lower() in JAKE]
    if jw:
        tgt[int((jw[0][0] - 0.12) * FPS):] = [MOOD["horny"].get(k, 0.0) for k in FACE]
    for w, (t0, t1) in zip(words, times):
        look = WORD_LOOK.get(w.lower())
        if not look: continue
        for f in range(max(0, int((t0 - 0.08) * FPS)), min(n, int((t1 + 0.25) * FPS))):   # held a beat past the word
            for k, v in look.items(): tgt[f, FACE.index(k)] = v
    # Jake: the brows waggle while he sings the name, and he bites his lip once the last "Jake" is out
    for t0, t1 in jw:
        for f in range(int(t0 * FPS), min(n, int(t1 * FPS))):
            wag = 0.5 + 0.5 * np.sin(2 * np.pi * 5.0 * (f / FPS - t0))
            tgt[f, FACE.index("brow_up_L")] = tgt[f, FACE.index("brow_up_R")] = 0.3 + 0.7 * wag
    if jw:
        for f in range(int((jw[-1][1] + 0.05) * FPS), n):
            tgt[f, FACE.index("bite")] = 1.0
    # blinks: quick closes on a steady clock, only while he looks over his shades
    pk, bl = FACE.index("peek"), FACE.index("blink")
    for f in range(n):
        ph = ((f / FPS) % BLINK_EVERY) / BLINK_EVERY
        if ph > 0.93 and tgt[f, pk] > 0.5: tgt[f, bl] = 1.0
    a = 1 - np.exp(-1.0 / (FPS * 0.08))                         # faces move slower than lips
    out = tgt.copy()
    for f in range(1, n):
        out[f] = out[f - 1] + a * (tgt[f] - out[f - 1])
        out[f, bl] = tgt[f, bl] if tgt[f, bl] > out[f, bl] else out[f, bl]   # a blink snaps shut
    return np.clip(out, 0, 1)


def main():
    args = sys.argv[1:]
    clips = args[args.index("--clips") + 1].split(",") if "--clips" in args else CLIPS
    use_whisper = "--whisper" in args
    lyrics = json.load(open(os.path.join(HULA, "data", "data_lyrics.json")))["victory_vocals"]
    table = json.load(open(os.path.join(HULA, "data", "data_phonics.json")))["words"]
    timing = json.load(open(os.path.join(HULA, "data", "data_word_timing.json")))["lines"]
    vox = json.load(open(os.path.join(HULA, "data", "data_vox.json")))
    model = None
    if use_whisper:
        import whisper
        model = whisper.load_model("base.en")
    data = json.load(open(OUT)) if os.path.exists(OUT) else {}
    data.update({"_note": "Jeff's mouth and face tracks for his sung lines (tools/boss_jeff/lipsync.py). Frames at fps from the start of the "
                          "clip file; each row is the blend-shape weights in 'shapes' order for jeff_boss.glb (mouth shapes, then face shapes).",
                 "fps": FPS, "shapes": SHAPES + FACE})
    data.setdefault("clips", {})
    bad = PATRICK.intersection(clips)
    if bad: sys.exit("refusing Patrick's lines: %s" % ", ".join(sorted(bad)))
    for c in list(data["clips"]):                # drop anything that is not Jeff's (an older run keyed E0, E1)
        if c not in CLIPS: del data["clips"][c]
    import whisper as _w          # only for its ffmpeg audio loader
    for c in clips:
        f = os.path.join(HULA, "audio", "vox", vox[c][0] + ".ogg")
        audio = _w.load_audio(f)
        env = envelope(audio)
        words = re.findall(r"[A-Za-z']+", lyrics[c])
        times, src = word_times(c, words, audio, env, use_whisper, model, timing)
        fr = track(words, times, env, len(audio) / SR, table)
        fr = np.concatenate([fr, face_track(c, words, times, len(fr))], axis=1)
        data["clips"][c] = {"text": lyrics[c], "timing": src,
                            "words": [[w, round(a, 3), round(b, 3)] for w, (a, b) in zip(words, times)],
                            "frames": [[round(float(x), 2) for x in row] for row in fr]}
        print("%-6s %-16s %3d frames  %s" % (c, src, len(fr), " ".join("%s@%.2f" % (w, a) for w, (a, b) in zip(words, times))))
    with open(OUT, "w") as fh:
        json.dump(data, fh, separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    main()

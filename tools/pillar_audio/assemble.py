"""Revision 2: install Jeff's SoulX spoken/shouted taunts + shit_call and write data_pillar_audio.json.

Reads:  SOLUX2_DIR/{taunt_1..6,shit_call}.wav   (soulx_meta2.py + soulx_run.py, Jeff's SoulX voice)
        SOLUX1_DIR/duet_*_jeff.wav              (existing SoulX duet takes, re-installed unchanged content)
        WORK/intro_captions.json                (build_songs.py, 134.4 BPM 150.5714 s intro)
Writes: godot/hula/audio/pillar/vox_jeff_taunt_1..6.ogg, vox_jeff_shit_call.ogg, vox_jeff_duet_1..4.ogg
        WORK/data_pillar_audio.json  (UTF-8 no BOM; copy to godot/hula/data/data_pillar_audio.json)
Prints the verification table. SUIT vox clips (vox_suit_*) are unchanged and only measured.

Usage: python assemble.py [--work DIR] [--soulx2 DIR] [--soulx3 DIR] [--soulx4 DIR] [--soulx1 DIR] [--no-duet] [--no-install]
  --no-install: only write WORK/data_pillar_audio.json + verification table (installed oggs untouched).
  --soulx4 (default WORK/soulx4/out): rev-5 pace re-renders (soulx_meta4.py); take priority over soulx3 per id.
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np, soundfile as sf, librosa

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PIL = os.path.join(ROOT, "godot", "hula", "audio", "pillar")
TMP = os.path.join(os.environ.get("TEMP", "."), "opencode")
SR = 44100

BPM = 134.4
INTRO_LEN = 150.5714
LOOP_LEN = 28.571428571
MARKS = {"rise_start": 1.5, "rise_end": 8.8, "lights_on": 9.2, "getup": 11.6, "sing_line": 14.6, "sing_end": 20.4,
         "fog": 20.6, "drop": 22.0, "s1": 22.0, "s2": 36.2857, "s3": 50.5714, "s4": 64.8571, "s5": 79.1429,
         "s6": 93.4286, "s7": 107.7143, "s8": 122.0, "s9": 136.2857, "end": 150.5714}

TEXT = {
    # revision 5 (pace fix): lines faster than taunt_8's pace were re-rendered in soulx4 (soulx_meta4.py);
    # the wordiest got shorter lyrics (taunt_1, taunt_10, taunt_11, shit_call). taunt_8 = pace reference, untouched.
    "jeff": {
        "taunt_1": "Climb like a bitch, tin can — Jeff's up here getting gay!",
        "taunt_2": "I'm gay, I'm loud, and I'm covered in shit — bow down, suit!",
        "taunt_3": "Gayness trumps all, fuckface — deal with it!",
        "taunt_4": "Mmm, Jeff's so gay I could shit a rainbow!",
        "taunt_5": "That pillar's the only thing that'll touch you tonight, tin can!",
        "taunt_6": "No fair! My hat, bitch — that's so not gay!",
        "taunt_7": "Jeff's ten feet of gay steel, baby — suck on that!",
        "taunt_8": "Hurry up before I shit on your whole family!",
        "taunt_9": "You call that a punch? My grandma's ass hits harder!",
        "taunt_10": "Gayest thing on this tower — you're a tin dick!",
        "taunt_11": "Gayness is the best trait of all — you ain't got it, suit!",
        "taunt_12": "Eat shit and die, little suit — Jeff's the king up here!",
        "shit_call": "Uh-oh! Jeff's gonna blow! Take cover, tin can — shit storm!",
    },
    "duets": [
        ("duet_1", "Jeff is gay, so gay — come and play!", "COMING UP! COMING UP! CLEAR THE WAY!"),
        ("duet_2", "Whose gayness trumps all? Say my name!", "J-E-F-F! JEFF'S GAYNESS TRUMPS ALL!"),
        ("duet_3", "Sing with me, tin can — gay and proud!", "BEEP BOOP BOP! I'M GAY AND PROUD!"),
        ("duet_4", "Gayness trumps all — now take your best shot!", "THRUSTERS ON! FULL THRUSTERS! COMING IN HOT!"),
    ],
    "barks": [("punch", "THRUSTERS ON!"), ("redline", "REDLINE!"), ("hurt", "ARGH! MY SUIT!"), ("win", "SUIT ONE! JEFF NONE!")],
}


def trim(y, thr=0.04, pre=0.006, fi_ms=3.0, fo_ms=15.0):
    hop = int(SR * 0.005)
    nfr = (len(y) + hop - 1) // hop
    e = np.array([np.sqrt(np.mean(y[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(nfr)])
    idx = np.nonzero(e > e.max() * thr)[0]
    a = max(0, idx[0] * hop - int(pre * SR)); b = min(len(y), (idx[-1] + 1) * hop)
    out = y[a:b].copy()
    f = min(len(out), int(fi_ms / 1000 * SR)); out[:f] *= np.linspace(0, 1, f)
    f = min(len(out), int(fo_ms / 1000 * SR)); out[-f:] *= np.linspace(1, 0, f)
    return out


def write_ogg(x, path, q=4, max_peak=0.865):
    x = np.asarray(x, dtype=np.float64).copy()
    with tempfile.TemporaryDirectory() as d:
        wv = os.path.join(d, "x.wav")
        for _ in range(6):
            sf.write(wv, x, SR, subtype="PCM_16")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wv, "-ac", "1", "-ar", str(SR),
                            "-c:a", "libvorbis", "-q:a", str(q), path], check=True)
            dec, _sr = sf.read(path, always_2d=True)
            pk = float(np.abs(dec).max())
            if pk <= max_peak + 1e-4:
                break
            x *= (max_peak * 0.99) / pk


TAUNT_IDS = ["taunt_%d" % i for i in range(1, 13)]
# rev 5: soulx4 re-renders (slower word durations) are installed without the old stretch_to floor; if a take still lands
# slightly fast, SLOW gives a mild pitch-preserving slow factor (phase vocoder, post-trim) to hit taunt_8's pace.
SLOW = {}


def install(soulx_wav, out_fn, lead_ms=8.0, tail_ms=80.0, rms_db=-16.0, thr=0.045, peak=0.86, stretch_to=None, slow=1.0):
    y, sr = sf.read(soulx_wav)
    if y.ndim > 1:
        y = y.mean(1)
    if sr != SR:
        y = librosa.resample(y.astype(np.float32), orig_sr=sr, target_sr=SR).astype(np.float64)
    if stretch_to and len(y) / SR < stretch_to:
        # short fast takes: pitch-preserved slow-down (phase vocoder) to the ~1.8 s taunt length; also helps clarity
        y = librosa.effects.time_stretch(y.astype(np.float32), rate=(len(y) / SR) / stretch_to).astype(np.float64)
    y = trim(y, thr=thr, pre=0.0)
    if slow != 1.0:
        # rev 5 pace trim: slow the (already trimmed) take by `slow` (e.g. 1.05) with the phase vocoder
        y = librosa.effects.time_stretch(y.astype(np.float32), rate=1.0 / slow).astype(np.float64)
    y = np.concatenate([np.zeros(int(lead_ms / 1000 * SR)), y, np.zeros(int(tail_ms / 1000 * SR))])
    f = int(0.050 * SR); y[-f:] *= np.linspace(1, 0, f) ** 1.5
    rms = np.sqrt(np.mean(y[np.abs(y) > 1e-4] ** 2))
    y *= 10 ** (rms_db / 20) / (rms + 1e-9)
    pk = np.abs(y).max()
    if pk > peak:
        y *= peak / pk
    write_ogg(y, os.path.join(PIL, out_fn), 4)
    return out_fn


def probe_info(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=channels,sample_rate,codec_name",
                          "-of", "default=nw=1", path], capture_output=True, text=True).stdout
    d = dict(line.split("=", 1) for line in out.strip().splitlines() if "=" in line)
    y, sr = sf.read(path, always_2d=True)
    mono = y.mean(1)
    hop = max(1, int(sr * 0.005))
    nf = len(mono) // hop
    e = np.sqrt(np.array([np.mean(mono[i * hop:(i + 1) * hop] ** 2) for i in range(nf)]))
    idx = np.nonzero(e > e.max() * 0.05)[0]
    idx2 = np.nonzero(e > e.max() * 0.01)[0]
    return dict(ffprobe=float(d["duration"]), dec=len(mono) / sr, ch=int(d["channels"]), sr=int(d["sample_rate"]),
                codec=d["codec_name"], lead=idx[0] * hop / sr, tail=(len(mono) - (idx2[-1] + 1) * hop) / sr,
                peak=float(np.abs(y).max()), rms=float(20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-12)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=os.path.join(TMP, "pillar_work"))
    ap.add_argument("--soulx2", default=None)
    ap.add_argument("--soulx3", default=None)
    ap.add_argument("--soulx4", default=None)
    ap.add_argument("--soulx6", default=None)
    ap.add_argument("--soulx1", default=os.path.join(TMP, "pillar_soulx", "out"))
    ap.add_argument("--no-duet", action="store_true")
    ap.add_argument("--no-install", action="store_true", help="skip re-encoding vox_jeff_*.ogg (JSON/captions only)")
    args = ap.parse_args()
    s2 = args.soulx2 or os.path.join(args.work, "soulx2", "out")
    caps = json.load(open(os.path.join(args.work, "intro_captions.json"), encoding="utf-8"))

    # Jeff taunts 1..12 + shit_call in SoulX voice: rev-5 pace re-renders in soulx4 (slower, no stretch floor) take
    # priority; the rest stay on the rev-3 soulx3 takes (stretch_to=2.05) / the already-installed v2 shit_call.
    s3 = args.soulx3 or os.path.join(args.work, "soulx3", "out")
    s4 = args.soulx4 or os.path.join(args.work, "soulx4", "out")
    s6 = args.soulx6 or os.path.join(args.work, "soulx6", "out")   # rev-6 pace-margin re-renders (taunt_9, taunt_10)
    if not args.no_install:
        for tid in TAUNT_IDS + ["shit_call"]:
            p6 = os.path.join(s6, tid + ".wav")
            p4 = os.path.join(s4, tid + ".wav")
            p3 = os.path.join(s3, tid + ".wav")
            if os.path.exists(p6):
                install(p6, "vox_jeff_%s.ogg" % tid, stretch_to=None)
            elif os.path.exists(p4):
                install(p4, "vox_jeff_%s.ogg" % tid, stretch_to=None, slow=SLOW.get(tid, 1.0))
            elif tid == "shit_call":
                continue                       # keep the installed v2 shit_call take
            elif os.path.exists(p3):
                # rev-3 takes (taunt_3/4/6/8): install from soulx3 only if the ogg is missing; never re-encode an
                # already-installed file (keeps the pace-reference taunt_8 + other untouched clips byte-identical)
                if not os.path.exists(os.path.join(PIL, "vox_jeff_%s.ogg" % tid)):
                    install(p3, "vox_jeff_%s.ogg" % tid, stretch_to=2.05)
            else:
                print("MISSING soulx3 take", p3)
    # duet calls: keep existing SoulX takes / existing installed files
    if not args.no_duet:
        for did, _, _ in TEXT["duets"]:
            p = os.path.join(args.soulx1, did + "_jeff.wav")
            if os.path.exists(p):
                install(p, "vox_jeff_%s.ogg" % did, lead_ms=10.0, rms_db=-16.0, thr=0.085, peak=0.85)

    def dur(fn):
        info = probe_info(os.path.join(PIL, fn))
        assert info["codec"] == "vorbis" and info["sr"] == 44100 and info["ch"] == 1, (fn, info)
        return round(info["dec"], 3)

    jeff_vox = []
    for tid in ("taunt_1", "taunt_2", "taunt_3", "taunt_4", "taunt_5", "taunt_6", "taunt_7", "taunt_8", "taunt_9",
                "taunt_10", "taunt_11", "taunt_12", "shit_call"):
        fn = "vox_jeff_%s.ogg" % tid
        jeff_vox.append({"id": tid, "file": "res://audio/pillar/" + fn, "text": TEXT["jeff"][tid], "dur": dur(fn)})
    duets = []
    for did, jt, st in TEXT["duets"]:
        jf = "vox_jeff_%s.ogg" % did; sf_ = "vox_suit_%s.ogg" % did
        duets.append({"id": did, "jeff_file": "res://audio/pillar/" + jf, "jeff_text": jt, "jeff_dur": dur(jf),
                      "suit_file": "res://audio/pillar/" + sf_, "suit_text": st, "suit_dur": dur(sf_)})
    barks = []
    for bid, bt in TEXT["barks"]:
        fn = "vox_suit_bark_%s.ogg" % bid
        barks.append({"id": bid, "file": "res://audio/pillar/" + fn, "text": bt, "dur": dur(fn)})

    data = {
        "intro": {"file": "res://audio/pillar/pillar_intro.ogg", "len": INTRO_LEN, "bpm": BPM, "song_start": 22.0,
                  "marks": MARKS, "captions": caps},
        "fight_loop": {"file": "res://audio/pillar/pillar_fight_loop.ogg", "bpm": BPM, "bars": 16, "len": LOOP_LEN},
        "jeff_vox": jeff_vox,
        "duets": duets,
        "barks": barks,
    }
    out_json = os.path.join(args.work, "data_pillar_audio.json")
    with open(out_json, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1); f.write("\n")
    print("wrote", out_json)

    files = [("intro", data["intro"]["file"], 150.55, 150.60), ("fight_loop", data["fight_loop"]["file"], 28.571, 28.572)]
    for j in jeff_vox:
        files.append(("jeff:" + j["id"], j["file"], 1.5, 3.3))
    for d in duets:
        files.append(("jeff:" + d["id"], d["jeff_file"], 1.1, 2.2))
        files.append(("suit:" + d["id"], d["suit_file"], 1.0, 2.2))
    for b in barks:
        files.append(("suit:" + b["id"], b["file"], 1.0, 2.2))
    print("%-16s %-30s %8s %8s %2s %6s %6s %6s %7s %7s" % ("what", "file", "ffprobe", "decoded", "ch", "lead", "tail", "peak", "rms dB", "chk"))
    ok = True
    for what, res, lo, hi in files:
        p = os.path.join(PIL, os.path.basename(res))
        if not os.path.exists(p):
            print("MISSING", p); ok = False; continue
        i = probe_info(p)
        good = lo - 0.01 <= i["ffprobe"] <= hi + 0.01 and abs(i["ffprobe"] - i["dec"]) < 0.03 and i["peak"] <= 0.89
        if i["ch"] == 1:
            good = good and i["lead"] <= 0.05 and i["tail"] <= 0.13
        ok = ok and good
        print("%-16s %-30s %8.3f %8.3f %2d %6.3f %6.3f %6.3f %7.2f %7s" % (
            what, os.path.basename(p), i["ffprobe"], i["dec"], i["ch"], i["lead"], i["tail"], i["peak"], i["rms"], "OK" if good else "CHECK"))
    for j in jeff_vox:
        assert abs(j["dur"] - probe_info(os.path.join(PIL, os.path.basename(j["file"])))["dec"]) < 0.002
    for d in duets:
        assert abs(d["jeff_dur"] - probe_info(os.path.join(PIL, os.path.basename(d["jeff_file"])))["dec"]) < 0.002
        assert abs(d["suit_dur"] - probe_info(os.path.join(PIL, os.path.basename(d["suit_file"])))["dec"]) < 0.002
    for b in barks:
        assert abs(b["dur"] - probe_info(os.path.join(PIL, os.path.basename(b["file"])))["dec"]) < 0.002
    print("ALL OK" if ok else "SOME CHECKS FAILED")


if __name__ == "__main__":
    main()

"""Install Jeff's SoulX sung duet clips and write godot/hula/data/data_pillar_audio.json.

Reads:  WORK/vox_manifest.json (Piper clips), WORK/intro_captions.json (build_songs.py), SOULX_DIR/duet_*_jeff.wav
Writes: godot/hula/audio/pillar/vox_jeff_duet_{1..4}.ogg (mono 44.1 kHz, trimmed, level-matched)
        WORK/data_pillar_audio.json (UTF-8, no BOM)
Prints a verification table (ffprobe + decoded durations, lead-in, tail, peak, RMS).

Usage: python assemble.py [--work DIR] [--soulx DIR]
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np, soundfile as sf, librosa

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PIL = os.path.join(ROOT, "godot", "hula", "audio", "pillar")
DATA = os.path.join(ROOT, "godot", "hula", "data")
TMP = os.path.join(os.environ.get("TEMP", "."), "opencode")
SR = 44100

TEXT = {
    "jeff": {
        "taunt_1": "You thought it'd be easy? This is just the start of the show!",
        "taunt_2": "I am Jeff! I am Jeff! And you know I'm so gay!",
        "taunt_3": "Gayness trumps all, so get out of my way!",
        "taunt_4": "Climb, climb, little suit, climb! Try to get up here and kiss my butt!",
        "taunt_5": "Eat my shit, tin can! Here comes the brown!",
        "taunt_6": "No fair! My hat! That's so not gay!",
        "shit_call": "Uh-oh! Jeff's gonna blow! Take cover, tin can — it's a shit storm!",
    },
    "duets": [
        ("duet_1", "Jeff is gay, so gay — come and play!", "COMING UP! COMING UP! CLEAR THE WAY!"),
        ("duet_2", "Whose gayness trumps all? Say my name!", "J-E-F-F! JEFF'S GAYNESS TRUMPS ALL!"),
        ("duet_3", "Sing with me, tin can — gay and proud!", "BEEP BOOP BOP! I'M GAY AND PROUD!"),
        ("duet_4", "Gayness trumps all — now take your best shot!", "REDLINE! PILLAR PUNCH! COMING IN HOT!"),
    ],
    "barks": [("punch", "PILLAR PUNCH!"), ("redline", "REDLINE!"), ("hurt", "ARGH! MY SUIT!"), ("win", "SUIT ONE! JEFF NONE!")],
}


def trim(y, thr=0.03, pre=0.006, fi_ms=3.0, fo_ms=15.0):
    hop = int(SR * 0.005)
    nfr = (len(y) + hop - 1) // hop
    e = np.array([np.sqrt(np.mean(y[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(nfr)])
    idx = np.nonzero(e > e.max() * thr)[0]
    a = max(0, idx[0] * hop - int(pre * SR)); b = min(len(y), (idx[-1] + 1) * hop)
    out = y[a:b].copy()
    f = min(len(out), int(fi_ms / 1000 * SR)); out[:f] *= np.linspace(0, 1, f)
    f = min(len(out), int(fo_ms / 1000 * SR)); out[-f:] *= np.linspace(1, 0, f)
    return out


def write_ogg(x, path, q=4, max_peak=0.87):
    x = np.asarray(x, dtype=np.float64).copy()
    with tempfile.TemporaryDirectory() as d:
        wv = os.path.join(d, "x.wav")
        for _ in range(5):
            sf.write(wv, x, SR, subtype="PCM_16")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wv, "-ac", "1", "-ar", str(SR),
                            "-c:a", "libvorbis", "-q:a", str(q), path], check=True)
            dec, _sr = sf.read(path, always_2d=True)
            pk = float(np.abs(dec).max())
            if pk <= max_peak + 1e-4:
                break
            x *= (max_peak * 0.99) / pk


def install_jeff_duet(soulx, name):
    y, sr = sf.read(os.path.join(soulx, name + ".wav"))
    if y.ndim > 1:
        y = y.mean(1)
    if sr != SR:
        y = librosa.resample(y.astype(np.float32), orig_sr=sr, target_sr=SR).astype(np.float64)
    y = trim(y, thr=0.085, pre=0.0)
    y = np.concatenate([np.zeros(int(0.010 * SR)), y, np.zeros(int(0.080 * SR))])
    f = int(0.050 * SR); y[-f:] *= np.linspace(1, 0, f) ** 1.5
    rms = np.sqrt(np.mean(y[np.abs(y) > 1e-4] ** 2))
    y *= 10 ** (-16.0 / 20) / (rms + 1e-9)
    pk = np.abs(y).max()
    if pk > 0.85:
        y *= 0.85 / pk
    fn = "vox_jeff_%s.ogg" % (name[:-5] if name.endswith("_jeff") else name)
    write_ogg(y, os.path.join(PIL, fn), 4)
    return fn


def probe_info(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=channels,sample_rate,codec_name",
                          "-of", "default=nw=1", path], capture_output=True, text=True).stdout
    d = dict(line.split("=", 1) for line in out.strip().splitlines() if "=" in line)
    y, sr = sf.read(path, always_2d=True)
    mono = y.mean(1)
    hop = int(sr * 0.005)
    e = np.array([np.sqrt(np.mean(mono[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(len(mono) // hop)])
    idx = np.nonzero(e > e.max() * 0.05)[0]
    lead = idx[0] * hop / sr
    # dead tail: trailing near-silence (below -40 dB of the loudest frame); decaying echo ring counts as content
    idx2 = np.nonzero(e > e.max() * 0.01)[0]
    tail = (len(mono) - (idx2[-1] + 1) * hop) / sr
    peak = float(np.abs(y).max())
    rms = float(20 * np.log10(np.sqrt(np.mean(mono ** 2)) + 1e-12))
    return dict(ffprobe=float(d["duration"]), dec=len(mono) / sr, ch=int(d["channels"]), sr=int(d["sample_rate"]),
                codec=d["codec_name"], lead=lead, tail=tail, peak=peak, rms=rms)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=os.path.join(TMP, "pillar_work"))
    ap.add_argument("--soulx", default=os.path.join(TMP, "pillar_soulx", "out"))
    args = ap.parse_args()
    man = json.load(open(os.path.join(args.work, "vox_manifest.json"), encoding="utf-8"))
    caps = json.load(open(os.path.join(args.work, "intro_captions.json"), encoding="utf-8"))

    # --- install Jeff's sung duet lines from SoulX output
    for did, _, _ in TEXT["duets"]:
        install_jeff_duet(args.soulx, did + "_jeff")

    def dur(fn):
        info = probe_info(os.path.join(PIL, fn))
        assert info["codec"] == "vorbis" and info["sr"] == 44100 and info["ch"] == 1, (fn, info)
        return round(info["dec"], 3)

    jeff_vox = []
    for tid in ("taunt_1", "taunt_2", "taunt_3", "taunt_4", "taunt_5", "taunt_6", "shit_call"):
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
        "intro": {"file": "res://audio/pillar/pillar_intro.ogg", "len": 50.0, "bpm": 168, "song_start": 4.0, "captions": caps},
        "fight_loop": {"file": "res://audio/pillar/pillar_fight_loop.ogg", "bpm": 168, "bars": 16, "len": 22.857142857},
        "jeff_vox": jeff_vox,
        "duets": duets,
        "barks": barks,
    }
    out_json = os.path.join(args.work, "data_pillar_audio.json")
    with open(out_json, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("wrote", out_json)

    # --- verification table over every listed file
    files = [("intro", data["intro"]["file"], 49.9, 50.1), ("fight_loop", data["fight_loop"]["file"], 22.85, 22.86)]
    for j in jeff_vox:
        files.append(("jeff:" + j["id"], j["file"], 0.8, 3.0))
    for d in duets:
        files.append(("jeff:" + d["id"], d["jeff_file"], 1.1, 2.2))
        files.append(("suit:" + d["id"], d["suit_file"], 1.0, 2.2))
    for b in barks:
        files.append(("suit:" + b["id"], b["file"], 1.0, 2.2))
    print("%-18s %-32s %8s %8s %2s %6s %6s %6s %7s %7s %7s" % ("what", "file", "ffprobe", "decoded", "ch", "lead", "tail", "peak", "rms dB", "lo", "hi"))
    ok = True
    for what, res, lo, hi in files:
        p = os.path.join(PIL, os.path.basename(res))
        if not os.path.exists(p):
            print("MISSING", p); ok = False; continue
        i = probe_info(p)
        good = (lo - 0.01 <= i["ffprobe"] <= hi + 0.01) and abs(i["ffprobe"] - i["dec"]) < 0.03 and i["peak"] <= 0.89
        if i["ch"] == 1:
            good = good and i["lead"] <= 0.05 and i["tail"] <= 0.13
        ok = ok and good
        print("%-18s %-32s %8.3f %8.3f %2d %6.3f %6.3f %6.3f %7.2f %7.2f %7.2f %s" % (
            what, os.path.basename(p), i["ffprobe"], i["dec"], i["ch"], i["lead"], i["tail"], i["peak"], i["rms"], lo, hi, "OK" if good else "CHECK"))
    for b in barks:
        pass
    # dur fields match decoded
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

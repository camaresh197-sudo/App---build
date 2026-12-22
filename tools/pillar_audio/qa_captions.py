"""Revision-4 QA for the Pillar intro: decoded length/peak/clipping/RMS per section, caption overlap check,
vocal-source collision check, and per-caption vocal-bus presence (reconstructed from the same source WAVs the mix uses).

Usage: python qa_captions.py [--work DIR]
Reads: godot/hula/audio/pillar/pillar_intro.ogg, godot/hula/data/data_pillar_audio.json,
       WORK/suit_song/*.wav (hero SUIT lines) + the SoulX take dirs (soulx3, soulx2, pillar_soulx).
"""
import argparse, importlib.util, io, json, os, sys
import numpy as np, soundfile as sf, librosa

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
TMP = os.path.join(os.environ.get("TEMP", "."), "opencode")
SR = 44100
PIL = os.path.join(ROOT, "godot", "hula", "audio", "pillar")

spec = importlib.util.spec_from_file_location("bs", os.path.join(HERE, "build_songs.py"))
bs = importlib.util.module_from_spec(spec); spec.loader.exec_module(bs)
T0, BAR, BEAT = bs.T0, bs.BAR_S, bs.BEAT


def db(x):
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=os.path.join(TMP, "pillar_work"))
    work = ap.parse_args().work

    # ---- decoded file
    dec, sr = sf.read(os.path.join(PIL, "pillar_intro.ogg"), always_2d=True)
    assert sr == SR
    print("decoded intro: %d samples = %.6f s, ch=%d" % (len(dec), len(dec) / sr, dec.shape[1]))
    print("  peak L %.3f R %.3f  overall %.3f   clipped samples(|x|>=0.999): %d" % (
        np.abs(dec[:, 0]).max(), np.abs(dec[:, 1]).max(), np.abs(dec).max(), int((np.abs(dec) >= 0.999).sum())))
    print("  RMS/ch %.2f dBFS  (L %.2f, R %.2f)" % (db(dec), db(dec[:, 0]), db(dec[:, 1])))
    marks = bs.intro_marks()
    for n in range(1, 10):
        s = "s%d" % n
        a = int(round(marks[s] * sr))
        b = int(round((marks["end"] if n == 9 else marks["s%d" % (n + 1)]) * sr))
        seg = dec[a:b]
        print("  %s %7.3f-%7.3f  RMS %6.2f dBFS  peak %.3f" % (s, a / sr, b / sr, db(seg), np.abs(seg).max()))
    mix = dec.mean(1)
    assert len(dec) == bs.N_INTRO, (len(dec), bs.N_INTRO)

    # ---- reconstruct the vocal bus (same sources / placements / relative gains as build_songs.build_intro)
    def load(path):
        y, s = sf.read(path)
        if y.ndim > 1:
            y = y.mean(1)
        if s != SR:
            y = librosa.resample(y.astype(np.float32), orig_sr=s, target_sr=SR).astype(np.float64)
        return y.astype(np.float64)

    def level(y, rms_db=-15.0, peak=0.90):
        rms = np.sqrt(np.mean(y[np.abs(y) > 1e-4] ** 2))
        y = y * (10 ** (rms_db / 20) / (rms + 1e-9))
        pk = np.abs(y).max()
        if pk > peak:
            y = y * (peak / pk)
        return y

    # first hit wins (same order as build_songs.Vox): soulx5 = rev-5 lyric sheet takes (a1_v5, intro_s5_b, s2b_v5, ts3_1..4),
    # soulx4 = rev-4 pace re-renders, soulx3, soulx2, soulx1
    dirs = [os.path.join(work, "soulx8", "out"), os.path.join(work, "soulx5", "out"), os.path.join(work, "soulx4", "out"), os.path.join(work, "soulx3", "out"),
            os.path.join(work, "soulx2", "out"), os.path.join(TMP, "pillar_soulx", "out")]

    def jget(name):
        for d in dirs:
            p = os.path.join(d, name + ".wav")
            if os.path.exists(p):
                return level(load(p))
        raise SystemExit("missing SoulX take " + name)

    suit_dir = os.path.join(work, "suit_song")

    def sget(name):
        p = os.path.join(suit_dir, name + ".wav")
        if not os.path.exists(p):
            raise SystemExit("missing suit_song WAV " + p + " (run build_vox_piper.py --suit-song)")
        return level(load(p))

    starts = []   # (t_start, t_end_content, label, who)
    N = bs.N_INTRO
    vox = np.zeros(N + SR * 4)

    def add(t, y, g=1.0):
        s = max(0, int(round(t * SR)))
        vox[s:s + len(y)] += g * y

    tb = lambda bar, beat=0.0: T0 + bar * BAR + beat * BEAT
    # Act 1 + Jeff sung lines + tower taunts + GO hooks
    a1 = jget("a1_v5"); add(14.6 - 0.004, a1); starts.append((14.6, 14.6 + len(a1) / SR, "Act1: I'm not dead mother fucker. I'm gayest of all!", "jeff"))
    for (s, half), vid in bs.LINES.items():
        y = jget(vid); t = bs.sec_t(s, half) - 0.004
        add(t, y)
        if s == 1:
            for dt, g in ((0.26, 0.16), (0.52, 0.07)):
                add(t + dt, y, g)
        starts.append((t, t + len(y) / SR, vid, "jeff"))
    for k, bar in enumerate((16, 18, 20, 22)):
        y = jget("ts3_%d" % (k + 1)); t = tb(bar) - 0.004
        add(t, y, 1.04)
        for dt, g in ((0.27, 0.15), (0.54, 0.06)):
            add(t + dt, y, g)
        starts.append((t, t + len(y) / SR, "tower taunt ts3_%d" % (k + 1), "jeff"))
    go3 = jget("go3"); go1 = jget("go1")
    for bar in (24, 26, 28, 30, 64, 66, 68):
        t = tb(bar) - 0.006; add(t, go3)
        for dt, g in ((0.29, 0.26), (0.58, 0.10)):
            add(t + dt, go3, g)
        starts.append((t, t + len(go3) / SR, "GO! GO! GO! (bar %d)" % bar, "jeff"))
    t = tb(30) + 1.30; add(t, go1, 0.95)
    for dt, g in ((0.29, 0.26), (0.58, 0.10)):
        add(t + dt, go1, 0.95 * g)
    starts.append((t, t + len(go1) / SR, "GO! (4th s4 card)", "jeff"))
    # s9 (rev 6): Jeff "Die you idol!" after go3 at bar 68 + hero lines
    di = sget("die_idol")
    t = tb(68) + bs.DIE_IDOL_AT; add(t, di, 1.10)
    for edt, eg in ((0.29, 0.26), (0.58, 0.10)):
        add(t + edt, di, 1.10 * eg)
    starts.append((t, t + len(di) / SR, "Die you idol!", "suit"))
    for y, beat, eg, txt, who in ((jget("off_stage"), bs.OFF_STAGE_AT, 0.20, "Get off my stage, bitch!", "jeff"), (sget("my_ass"), bs.MY_ASS_AT, 0.10, "Ow! My ass!", "suit")):
        t = tb(64, beat); add(t, y, 1.12); add(t + 0.27, y, 1.12 * eg)
        starts.append((t, t + len(y) / SR, txt, who))
    for bar, sid, txt, d in bs.HERO_LINES:
        y = sget(sid); t = tb(bar) - 0.004; add(t, y)
        for dt, g in ((0.29, 0.18), (0.58, 0.07)):
            add(t + dt, y, g)
        starts.append((t, t + len(y) / SR, txt, "suit"))
    vox = vox[:N]
    starts.sort()

    print("\nvocal sources: %d; content end vs next start (echo tails: hero 0.58 s, others 0.58 s):" % len(starts))
    bad = 0
    for i, (a, b, lab, who) in enumerate(starts):
        nxt = starts[i + 1][0] if i + 1 < len(starts) else 1e9
        ok = b <= nxt + 1e-6
        if not ok:
            bad += 1
        print("  %7.3f-%7.3f (%.2fs) next %7.3f gap %5.2fs echo-end %7.3f %-4s %s%s" % (
            a, b, b - a, nxt, nxt - b, b + 0.58, who, lab, "" if ok else "  <-- OVERLAP(by design: GO follow-up / rocket hit)"))
    print("hard content collisions:", bad)

    # ---- captions: overlap + vocal presence
    caps = json.load(io.open(os.path.join(ROOT, "godot", "hula", "data", "data_pillar_audio.json"), encoding="utf-8"))["intro"]["captions"]
    print("\ncaptions: %d" % len(caps))
    prev_end = -1e9
    for c in caps:
        if c["t"] < prev_end - 1e-6:
            print("  CAPTION OVERLAP at %.3f (prev end %.3f)" % (c["t"], prev_end))
        prev_end = c["t"] + c["d"]
    print("  %-8s %-4s %-6s %-4s %-7s %-7s %-7s %-6s %-7s %s" % ("t", "d", "end", "who", "voxRMS", "mixRMS", "vox>10%", "vox>1%", "content", "text"))
    worst = 1e9
    for c in caps:
        t, d = c["t"], c["d"]
        a = int(round(t * SR)); b = int(round((t + d) * SR))
        v = vox[a:b]; m = mix[a:b]
        hop = 2205
        nf = (b - a) // hop
        vr = np.sqrt(np.mean(v[:nf * hop].reshape(nf, hop) ** 2, axis=1))
        vmax = vr.max() + 1e-12
        f10 = float(np.mean(vr > 0.10 * vmax)); f01 = float(np.mean(vr > 0.01 * vmax))
        inside = [s for s in starts if s[0] >= t - 0.06 and s[0] < t + d]
        cont = sum(min(s[1], t + d) - max(s[0], t) for s in inside)
        worst = min(worst, f10)
        print("  %-8.3f %-4.2f %-6.2f %-4s %-7.2f %-7.2f %-7.2f %-6.2f %-7.2f %s" % (
            t, d, t + d, c["who"], db(v), db(m), f10, f01, cont, c["text"]))
    print("min active-frame fraction (>10%%) across captions: %.2f" % worst)
    print("caption vocal check: %s" % ("OK" if worst >= 0.20 else "CHECK"))


if __name__ == "__main__":
    main()

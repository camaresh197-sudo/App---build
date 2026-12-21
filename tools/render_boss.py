"""Fast render of the Jeff and Patrick boss fight (video + Master-bus audio) or an audio-only preview.

Same idea as tools/render_anthem.py (raw RGBA pipe to ffmpeg/libx264 plus a parallel low-res audio pass),
driven through shotter.gd's `boss` QA mode in god mode (the hero cannot die; the song plays through).

  python3 tools/render_boss.py out.mp4 [--end 30] [--start 0] [--fps 24] [--scale 0.5]
  python3 tools/render_boss.py out.wav --audio-only [--start 40 --end 70]

Passes (Godot's MovieMaker only writes AVI, so audio comes from an AVI's PCM track; needs a display, so
Godot runs under xvfb-run with llvmpipe when DISPLAY is unset):
  audio : BOSS_AUDIO_ONLY=1 BOSS_SKIP_HERO=1, tiny window, --write-movie, all 3D/SubViewports off
  video : BOSS_SKIP_HERO=1, the raw recorder autoload from render_anthem.py (frames -> ffmpeg), parallel
Times are movie time from launch; --start/--end trim the audio and skip the frame readback before --start
(the fight is simulated from t=0 either way, so --start saves only the readback/encode, not the simulation).
Needs godot (PATH or GODOT=...), ffmpeg, xvfb-run (when DISPLAY is unset). Prints duration, loudness, peak,
clipping count and wall time.
"""
import argparse, array, os, re, shutil, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_anthem as ra  # RAW_RECORDER_GD, find_godot, REPO, HULA

SHOT_ARGS = ["boss", "-", "god"]   # shotter.gd: out_dir 0 boss - god


def make_project(tmp, name, w, h, recorder):
    proj = os.path.join(tmp, name)
    os.makedirs(proj)
    for e in os.scandir(ra.HULA):
        if e.name == "project.godot":
            continue
        dst = os.path.join(proj, e.name)
        # Windows unprivileged sessions have no symlink right: junction dirs (assets) and copy loose files
        if os.name == "nt":
            if e.is_dir(follow_symlinks=False): ra._junction(dst, e.path)
            else: shutil.copy2(e.path, dst)
        else:
            os.symlink(e.path, dst)
    text = open(os.path.join(ra.HULA, "project.godot"), encoding="utf-8").read()
    text = ra._set_project_value(text, "window/size/window_width_override", w)
    text = ra._set_project_value(text, "window/size/window_height_override", h)
    if recorder:
        text = text.replace('Updater="*res://scripts/updater.gd"',
                            'Updater="*res://scripts/updater.gd"\nAnthemRawRecorder="*res://_raw_recorder.gd"', 1)
        gd = ra.RAW_RECORDER_GD
        # skip readback before ANTHEM_RAW_START frames (still simulates/draws them)
        gd = gd.replace("func _on_post_draw() -> void:\n\tif ff == null:\n\t\treturn\n",
                        "var seen := 0\nfunc _keep(k: int) -> bool:\n"
                        "\tvar st := int(OS.get_environment(\"ANTHEM_RAW_START\"))\n"
                        "\tvar ev := maxi(1, int(OS.get_environment(\"ANTHEM_RAW_EVERY\")))\n"
                        "\treturn k >= st and (k - st) % ev == 0\n"
                        "func _on_post_draw() -> void:\n\tif ff == null:\n\t\treturn\n\tseen += 1\n"
                        "\tif not _keep(seen - 1):\n\t\treturn\n")
        # frames before ANTHEM_RAW_START are not rendered at all (3D viewports off): a parallel segment worker
        # simulates the fight from t=0 (cheap) but only pays for the 3D frames of its own window
        gd += """
var _skip := false
func _process(_d: float) -> void:
	var want := not _keep(seen)   # frame index about to be drawn: only every ANTHEM_RAW_EVERY-th frame from START is rendered
	if not want and not _skip:
		return
	if want:
		get_tree().root.set_meta("qa_skip_render", true)
	else:
		get_tree().root.remove_meta("qa_skip_render")
	_skip = want
	for n in get_tree().root.find_children("*", "SubViewport", true, false):
		if n.name != "AnthemRawRecorder": (n as SubViewport).render_target_update_mode = SubViewport.UPDATE_DISABLED if want else SubViewport.UPDATE_ALWAYS
"""
        open(os.path.join(proj, "_raw_recorder.gd"), "w", encoding="utf-8").write(gd)
    open(os.path.join(proj, "project.godot"), "w", encoding="utf-8").write(text)
    return proj


def gcmd(godot, proj, extra, qdir):
    c = [godot, "--path", proj] + extra + ["--"] + [qdir, "0"] + SHOT_ARGS
    if not os.environ.get("DISPLAY") and shutil.which("xvfb-run"):
        c = ["xvfb-run", "-a"] + c
    return c


def analyse(wav):
    """duration, RMS dBFS, peak dBFS, clipped sample count, integrated LUFS (ffmpeg ebur128)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-f", "s16le", "-ac", "2", "-ar", "48000", "-"],
                         capture_output=True).stdout
    s = array.array("h"); s.frombytes(raw[: len(raw) // 2 * 2])
    try:
        import numpy as np
        a = np.frombuffer(s, dtype=np.int16).astype(np.float64)
        peak = int(np.abs(a).max()) if a.size else 0
        rms = float(np.sqrt((a * a).mean())) if a.size else 0.0
        clips = int((np.abs(a) >= 32767).sum())
    except ImportError:
        peak = max((abs(x) for x in s), default=0)
        rms = (sum(x * x for x in s) / max(1, len(s))) ** 0.5
        clips = sum(1 for x in s if x >= 32767 or x <= -32767)
    db = lambda v: 20 * __import__("math").log10(max(v, 1e-9) / 32768.0)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", wav, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r)
    print(f"audio: {len(s) / 2 / 48000:.2f} s  RMS {db(rms):.1f} dBFS  peak {db(peak):.2f} dBFS  "
          f"clipped samples {clips}  integrated {m[-1] if m else '?'} LUFS")
    if peak < 100:
        print("WARNING: audio is silent")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", help=".mp4 (video+audio) or .wav (with --audio-only)")
    ap.add_argument("--audio-only", action="store_true")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=90.0, help="seconds (the song is 86.5 s; default 90)")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--scale", type=float, default=0.5, help="render size vs 1544x720 (default 0.5)")
    ap.add_argument("--vs", type=float, default=None,
                    help="3D viewport pixels per field unit (game default 2.0 = 1544x720; default here 2*scale)")
    ap.add_argument("--msaa", action="store_true", help="keep the game's 2x MSAA on the 3D viewport (slower)")
    ap.add_argument("--jobs", type=int, default=max(1, os.cpu_count() or 2),
                    help="parallel video segment workers (default all cpus: the audio pass is done in about a minute)")
    ap.add_argument("--every", type=int, default=1,
                    help="draw and encode only every Nth frame (the fight still simulates every frame); video only, no audio. "
                         "--every 12 at 24 fps = 2 stills/s, roughly 6x faster")
    ap.add_argument("--stills", default=None, metavar="DIR", help="with --every: also write the kept frames as PNGs into DIR")
    ap.add_argument("--lp-threads", type=int, default=None,
                    help="llvmpipe rasteriser threads per Godot process (default 1: one process per core beats N processes x N threads)")
    ap.add_argument("--shader-cache", default="/tmp/boss_mesa_cache",
                    help="Mesa shader cache dir, shared by all workers and kept between runs (empty = off)")
    ap.add_argument("--preset", default="ultrafast")
    ap.add_argument("--crf", default="20")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--no-import", action="store_true", help="skip the Godot re-import before rendering")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    godot = ra.find_godot()
    fps = a.fps if not a.audio_only else 30   # audio pass: fixed step only sets the sim step; 30 keeps the SFX timing close
    if a.audio_only:
        fps = 60                                # the real game ticks ~60/s: closest to normal SFX scheduling
    frames = int(round(a.end * fps))
    # the temp projects symlink the repo's .godot cache and never import: re-import first, or renders silently use
    # stale models (W349: the 12-15 cache hid every GLB change of 12-18). Quick when nothing changed.
    if not a.no_import:
        ti = time.time()
        r = subprocess.run([godot, "--headless", "--path", ra.HULA, "--import"], capture_output=True, text=True)
        print(f"import: rc {r.returncode}, {time.time() - ti:.1f} s")
    tmp = tempfile.mkdtemp(prefix="boss_render_")
    t0 = time.time()
    ok = False
    try:
        W, H = 1544, 720
        aw, ah = max(2, W // 8), max(2, H // 8)
        audio_avi = os.path.join(tmp, "audio.avi")
        ap_proj = make_project(tmp, "audio_proj", aw, ah, False)
        base_env = dict(os.environ, LP_NUM_THREADS=str(a.lp_threads or 1))
        if a.shader_cache:
            os.makedirs(a.shader_cache, exist_ok=True)
            base_env.update(MESA_SHADER_CACHE_DIR=a.shader_cache, MESA_GLSL_CACHE_DIR=a.shader_cache,
                            MESA_SHADER_CACHE_MAX_SIZE="1G")
        env_a = dict(base_env, BOSS_AUDIO_ONLY="1", BOSS_SKIP_HERO="1")
        cmd_a = gcmd(godot, ap_proj, ["--write-movie", audio_avi, "--fixed-fps", str(fps), "--disable-vsync",
                                      "--quit-after", str(frames)], os.path.join(tmp, "qa_a"))
        la = open(os.path.join(tmp, "audio.log"), "wb")
        sparse = a.every > 1 and not a.audio_only
        pa = None if sparse else subprocess.Popen(cmd_a, stdout=la, stderr=subprocess.STDOUT, env=env_a)
        pvs = []
        segs = []
        if not a.audio_only:
            vw, vh = int(round(W * a.scale)) & ~1, int(round(H * a.scale)) & ~1
            f0, f1 = int(a.start * a.fps), int(round(a.end * a.fps))
            n = max(1, min(a.jobs, (f1 - f0) // 12))
            for k in range(n):                       # parallel segments: each simulates from 0, renders only its frames
                e = max(1, a.every)
                s0 = f0 + ((f1 - f0) * k // n) // e * e; s1 = f0 + ((f1 - f0) * (k + 1) // n) // e * e if k < n - 1 else f1
                seg = os.path.join(tmp, f"seg{k}.mp4"); segs.append(seg)
                vproj = make_project(tmp, f"video_proj{k}", vw, vh, True)
                env_v = dict(base_env, BOSS_SKIP_HERO="1", ANTHEM_RAW_THREADS="1", ANTHEM_RAW_OUT=seg, ANTHEM_RAW_FPS=str(max(1, a.fps // max(1, a.every))), ANTHEM_RAW_EVERY=str(max(1, a.every)),
                             ANTHEM_RAW_SIZE=f"{vw}x{vh}", ANTHEM_RAW_PRESET=a.preset, ANTHEM_RAW_CRF=str(a.crf),
                             ANTHEM_RAW_STATUS=os.path.join(tmp, f"st{k}.json"), ANTHEM_RAW_START=str(s0))
                env_v["BOSS_VS"] = str(a.vs if a.vs else 2.0 * a.scale)
                if not a.msaa:
                    env_v["BOSS_NO_MSAA"] = "1"
                cmd_v = gcmd(godot, vproj, ["--fixed-fps", str(a.fps), "--disable-vsync", "--quit-after", str(s1)],
                             os.path.join(tmp, f"qa_v{k}"))
                lv = open(os.path.join(tmp, f"video{k}.log"), "wb")
                pvs.append(subprocess.Popen(cmd_v, stdout=lv, stderr=subprocess.STDOUT, env=env_v))
        ra_ = pa.wait() if pa else 0; ta = time.time() - t0
        rvs = [p.wait() for p in pvs]; tv = time.time() - t0
        if not sparse and (not os.path.exists(audio_avi) or os.path.getsize(audio_avi) < 1000):
            print(ra._tail(os.path.join(tmp, "audio.log"))); raise SystemExit(f"audio pass failed (exit {ra_})")
        for k, seg in enumerate(segs):
            if not os.path.exists(seg) or os.path.getsize(seg) < 100:
                print(ra._tail(os.path.join(tmp, f"video{k}.log"))); raise SystemExit(f"video segment {k} failed (exit {rvs[k]})")
        vid = os.path.join(tmp, "video.mp4")
        if segs:
            lst = os.path.join(tmp, "segs.txt")
            open(lst, "w").write("".join(f"file '{x}'\n" for x in segs))
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid], check=True)
        trim = ["-ss", f"{a.start:.3f}", "-t", f"{a.end - a.start:.3f}"]
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        if sparse:
            shutil.copyfile(vid, out)
            if a.stills:
                os.makedirs(a.stills, exist_ok=True)
                for f in os.listdir(a.stills):
                    if f.startswith("still_"): os.remove(os.path.join(a.stills, f))
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", vid, "-fps_mode", "passthrough",
                                os.path.join(a.stills, "still_%04d.png")], check=True)
                step = a.every / a.fps
                print(f"stills: {len(os.listdir(a.stills))} PNGs in {a.stills}; still_NNNN is at {a.start:.2f} s + (NNNN-1) x {step:.3f} s")
        elif a.audio_only:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", audio_avi] + trim + ["-vn", "-c:a", "pcm_s16le", out], check=True)
        else:
            # the video file starts at --start already (frames before it were not written)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", vid, "-ss", f"{a.start:.3f}", "-t", f"{a.end - a.start:.3f}",
                            "-i", audio_avi, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
                            "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
        wall = time.time() - t0
        ok = True
        if sparse:
            pass
        elif a.audio_only:
            analyse(out)
        else:
            wav = os.path.join(tmp, "a.wav")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", out, "-vn", wav], check=True)
            analyse(wav)
        dur = a.end - a.start
        print(f"wrote {out}: {dur:.1f} s window, wall {wall:.1f} s (audio pass {ta:.1f}, video pass {tv:.1f}), "
              f"speed {dur / wall:.2f}x real time")
    finally:
        if a.keep or not ok:
            print("temp kept:", tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

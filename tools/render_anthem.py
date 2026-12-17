"""Fast QA render of the Trump anthem level (dead/face-shot or kill/helicopter ending).

Default (`--method raw`) uses two parallel Godot passes:
  1. Video: the game runs uncapped under `--fixed-fps` while a temporary autoload reads the 1544x720
     RGBA viewport after each draw and pipes it straight to ffmpeg/libx264. This bypasses Godot's
     MovieWriter (scalar JPEG + synchronous readback) and has no MJPEG intermediate.
  2. Audio: the same deterministic QA run in a tiny (193x90) temporary project with Godot Movie Maker as a
     frame-locked 48 kHz PCM recorder; its video is discarded. It runs with `ANTHEM_AUDIO_ONLY=1` (and
     `ANTHEM_SKIP_HERO=1`): GDScript skips 3D/SubViewport drawing and visual-only update work but keeps
     all audio/timers/state, so the pass is bit-identical to the fully drawn PCM and takes ~3.8 s solo.
     The video pass also sets `ANTHEM_SKIP_HERO=1` to skip unused hero3d/menu art/cutscene startup.
     QA PNG stills are skipped (`ANTHEM_QA_STILLS=0`); older source copies are temp-patched if needed.
The video and audio are muxed with `-c:v copy` and AAC 192k. Measured: 19.7 s for the 47 s fail clip
and 45.0 s for the 112 s kill ending, 15.9/42.7 MB MP4 at 1544x720/24 fps (vs 51.8 s under `--method movie`).
`--method movie` keeps the old single MovieMaker AVI + ffmpeg encode path (slower fallback/oracle).

Usage:
  python tools/render_anthem.py [fail|kill] [out.mp4] [--method raw|movie] [--fps 24]
                                [--speed 1.0] [--kill-delay 1.2] [--preset veryfast] [--crf 17]
                                [--keep-avi]
Defaults: mode fail, out preview/anthem_<mode>.mp4, method raw, fps 24 (30 available; 15/20 rough
previews). Kill mode needs kill_delay (seconds of finding the shooter before QA taps him; 1.2).
Requires godot (PATH, GODOT env var, or the default Godot 4.6.3 install path) and ffmpeg on PATH.
Windows temp projects use directory junctions (`mklink /J`) to the project assets, so no big copies.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HULA = os.path.join(REPO, "godot", "hula")
DEFAULT_GODOT = r"C:\Users\Camden\AppData\Local\Programs\Godot\4.6.3\Godot_v4.6.3-stable_win64_console.exe"

RAW_RECORDER_GD = r'''extends Node
# Temporary autoload used only by tools/render_anthem.py (copied into a temp project copy, never committed).
var ff: FileAccess
var pid := -1
var frames := 0
var out_path := ""
var status_path := ""
var fps := 24
var preset := "veryfast"
var crf := "17"
var size_arg := ""
var t0 := 0
var err_msg := ""
var ff_exit := -1
var closed := false

func _ready() -> void:
	out_path = OS.get_environment("ANTHEM_RAW_OUT")
	if out_path == "":
		return
	fps = int(OS.get_environment("ANTHEM_RAW_FPS")) if OS.get_environment("ANTHEM_RAW_FPS") != "" else 24
	preset = OS.get_environment("ANTHEM_RAW_PRESET") if OS.get_environment("ANTHEM_RAW_PRESET") != "" else "veryfast"
	crf = OS.get_environment("ANTHEM_RAW_CRF") if OS.get_environment("ANTHEM_RAW_CRF") != "" else "17"
	status_path = OS.get_environment("ANTHEM_RAW_STATUS")
	size_arg = OS.get_environment("ANTHEM_RAW_SIZE")
	if size_arg == "":
		var vs: Vector2i = get_viewport().size
		size_arg = "%dx%d" % [vs.x, vs.y]
	var args := PackedStringArray(["-y", "-hide_banner", "-loglevel", "error",
		"-f", "rawvideo", "-pix_fmt", "rgba", "-s", size_arg, "-r", str(fps),
		"-i", "pipe:0", "-an", "-c:v", "libx264", "-preset", preset, "-crf", crf])
	var threads := OS.get_environment("ANTHEM_RAW_THREADS")
	if threads != "":
		args.append_array(PackedStringArray(["-threads", threads]))
	args.append_array(PackedStringArray(["-pix_fmt", "yuv420p", "-movflags", "+faststart", out_path]))
	var d := OS.execute_with_pipe("ffmpeg", args, true)
	if d.is_empty() or not d.has("stdio") or d.stdio == null:
		err_msg = "OS.execute_with_pipe failed"
		print("rawrec: ", err_msg)
		_write_status()
		return
	ff = d.stdio
	pid = int(d.pid)
	RenderingServer.frame_post_draw.connect(_on_post_draw)
	t0 = Time.get_ticks_msec()
	print("rawrec: armed out=", out_path, " size=", size_arg, " fps=", fps, " preset=", preset, " crf=", crf, " pid=", pid)

func _on_post_draw() -> void:
	if ff == null:
		return
	var img: Image = get_viewport().get_texture().get_image()
	if img.get_format() != Image.FORMAT_RGBA8:
		img.convert(Image.FORMAT_RGBA8)
	if frames == 0:
		var sz := img.get_size()
		print("rawrec: first frame ", sz, " fmt=", img.get_format())
		var parts := size_arg.split("x")
		if parts.size() == 2 and (sz.x != int(parts[0]) or sz.y != int(parts[1])):
			print("rawrec: WARNING viewport ", sz, " != expected ", size_arg)
	ff.store_buffer(img.get_data())
	frames += 1

func _exit_tree() -> void:
	if out_path == "":
		return
	if RenderingServer.frame_post_draw.is_connected(_on_post_draw):
		RenderingServer.frame_post_draw.disconnect(_on_post_draw)
	if ff != null and not closed:
		ff.flush()
		ff.close()
		ff = null
		closed = true
	var tw := Time.get_ticks_msec()
	while pid > 0 and OS.is_process_running(pid):
		OS.delay_msec(20)
		if Time.get_ticks_msec() - tw > 120000:
			err_msg = "timeout waiting for ffmpeg"
			print("rawrec: ", err_msg)
			break
	if pid > 0:
		ff_exit = OS.get_process_exit_code(pid)
	print("rawrec: done frames=", frames, " wall=", snappedf((Time.get_ticks_msec() - t0) / 1000.0, 2), " ffmpeg_exit=", ff_exit, " err=", err_msg)
	_write_status()

func _write_status() -> void:
	if status_path == "":
		return
	var f := FileAccess.open(status_path, FileAccess.WRITE)
	if f == null:
		return
	var parts := size_arg.split("x")
	f.store_string(JSON.stringify({
		"frames": frames,
		"ffmpeg_exit": ff_exit,
		"error": err_msg,
		"width": int(parts[0]) if parts.size() == 2 else 0,
		"height": int(parts[1]) if parts.size() == 2 else 0,
		"fps": fps
	}))
'''


def find_godot():
    for p in (os.environ.get("GODOT"), DEFAULT_GODOT, shutil.which("godot"), shutil.which("godot4")):
        if p and os.path.exists(p):
            return p
    raise SystemExit("godot executable not found (set GODOT=...)")


def _set_project_value(text, key, value):
    pat = re.compile(rf"^{re.escape(key)}=.*$", re.M)
    if pat.search(text):
        return pat.sub(f"{key}={value}", text, count=1)
    return text.replace("[display]\n", f"[display]\n{key}={value}\n", 1)


def _junction(link, target):
    try:
        subprocess.run(["cmd", "/c", "mklink", "/J", link, target], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        # Non-Windows / no cmd fallback: a plain copy works, just costs disk/time.
        shutil.copytree(target, link)


def _patch_temp_scripts(proj):
    """Temp-copy-only patches (the repo's game scripts stay untouched):
    - boss_hall.gd: wall-clock hover/moving-light time -> game time, so a fast offline render has the
      same motion as a normal real-time run instead of lights running at capture speed (~2x).
    - shotter.gd QA stills: writing ~40 1544x720 PNGs during the movie isn't needed for the clip and
      costs ~2 s of capture time; keep all state/taken/prints, just skip the save_png calls.
    """
    bh = os.path.join(proj, "scripts", "boss_hall.gd")
    if os.path.exists(bh):
        s = open(bh, encoding="utf-8").read()
        old = "var now := Time.get_ticks_msec() * 0.001"
        if old in s:
            open(bh, "w", encoding="utf-8", newline="").write(s.replace(old, "var now := t", 1))
    sh = os.path.join(proj, "scripts", "shotter.gd")
    if os.path.exists(sh):
        s = open(sh, encoding="utf-8").read()
        reps = [
            ('get_viewport().get_texture().get_image().save_png("%s/06_shooter.png" % out); taken["06_shooter"] = true',
             'taken["06_shooter"] = true'),
            ('get_viewport().get_texture().get_image().save_png("%s/08_killed.png" % out); taken["08_killed"] = true',
             'taken["08_killed"] = true'),
            ('get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, nm])', 'pass'),
        ]
        if all(s.count(a) == 1 for a, _ in reps):
            for a, b in reps:
                s = s.replace(a, b)
            open(sh, "w", encoding="utf-8", newline="").write(s)


def _make_temp_project(tmp, name, proj_text, width, height, raw_recorder=False):
    """Copy project files + scripts, junction the big asset dirs, and set the window override."""
    proj = os.path.join(tmp, name)
    os.makedirs(proj)
    for entry in os.scandir(HULA):
        dst = os.path.join(proj, entry.name)
        if entry.is_dir(follow_symlinks=False):
            if entry.name == "scripts":
                shutil.copytree(entry.path, dst)       # copied so temp-only script patches can be applied
            else:
                _junction(dst, entry.path)
        else:
            shutil.copy2(entry.path, dst)
    _patch_temp_scripts(proj)
    text = _set_project_value(proj_text, "window/size/window_width_override", width)
    text = _set_project_value(text, "window/size/window_height_override", height)
    if raw_recorder:
        if "Updater=" in text:
            text = text.replace('Updater="*res://scripts/updater.gd"',
                                'Updater="*res://scripts/updater.gd"\nAnthemRawRecorder="*res://_anthem_raw_recorder.gd"', 1)
        else:
            text = text.replace("[autoload]\n", '[autoload]\nAnthemRawRecorder="*res://_anthem_raw_recorder.gd"\n', 1)
        with open(os.path.join(proj, "_anthem_raw_recorder.gd"), "w", encoding="utf-8", newline="") as f:
            f.write(RAW_RECORDER_GD)
    with open(os.path.join(proj, "project.godot"), "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return proj


def _qa_args(out_dir, a):
    args = [out_dir, "0", "anthem", a.mode, str(a.speed)]
    if a.mode == "kill":
        args.append(str(a.kill_delay))
    return args


def _tail(path, n=3000):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()[-n:]
    except OSError:
        return ""


def _run_movie(a, tmp, out, godot):
    avi = os.path.join(tmp, "anthem.avi")
    qa = os.path.join(tmp, "qa")
    t0 = time.time()
    gargs = [godot, "--path", HULA, "--write-movie", avi,
             "--fixed-fps", str(a.fps), "--disable-vsync", "--"] + _qa_args(qa, a)
    print("render:", " ".join(gargs), flush=True)
    log = os.path.join(tmp, "godot.log")
    with open(log, "wb") as lf:
        rc = subprocess.run(gargs, stdout=lf, stderr=subprocess.STDOUT).returncode
    if rc != 0:
        print(_tail(log))
        raise SystemExit(f"godot movie failed: exit {rc} (log {log})")
    t1 = time.time()
    print(f"Godot movie done in {t1 - t0:.1f}s ({os.path.getsize(avi) / 1e6:.1f} MB AVI)", flush=True)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", avi,
           "-c:v", "libx264", "-preset", a.preset, "-crf", str(a.crf), "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out]
    rc = subprocess.run(cmd).returncode
    if rc != 0:
        raise SystemExit(f"ffmpeg failed: {rc}")
    t2 = time.time()
    print(f"rendered {out} in {t2 - t1:.1f}s encode, {t2 - t0:.1f}s total "
          f"({os.path.getsize(out) / 1e6:.1f} MB, preset {a.preset} crf {a.crf}, fps {a.fps}, method movie)", flush=True)
    return t2 - t0


def _run_raw(a, tmp, out, godot):
    t0 = time.time()
    with open(os.path.join(HULA, "project.godot"), encoding="utf-8") as f:
        proj_text = f.read()
    wm = re.search(r"^window/size/window_width_override=(\d+)", proj_text, re.M)
    hm = re.search(r"^window/size/window_height_override=(\d+)", proj_text, re.M)
    ww = re.search(r"^window/size/viewport_width=(\d+)", proj_text, re.M)
    hh = re.search(r"^window/size/viewport_height=(\d+)", proj_text, re.M)
    full_w = int(wm.group(1)) if wm else (int(ww.group(1)) if ww else 1544)
    full_h = int(hm.group(1)) if hm else (int(hh.group(1)) if hh else 720)
    audio_w = max(2, full_w // 8)          # 193x90 for 1544x720: exact 1/8 scale, odd size is fine for MJPEG
    audio_h = max(2, full_h // 8)
    audio_proj = _make_temp_project(tmp, "audio_proj", proj_text, audio_w, audio_h, raw_recorder=False)
    video_proj = _make_temp_project(tmp, "video_proj", proj_text, full_w, full_h, raw_recorder=True)
    audio_avi = os.path.join(tmp, "audio.avi")
    video_mp4 = os.path.join(tmp, "video.mp4")
    status_path = os.path.join(tmp, "raw_status.json")
    log_a = os.path.join(tmp, "audio.log")
    log_v = os.path.join(tmp, "video.log")
    audio_cmd = [godot, "--path", audio_proj, "--write-movie", audio_avi,
                 "--fixed-fps", str(a.fps), "--disable-vsync", "--"] + _qa_args(os.path.join(tmp, "qa_audio"), a)
    video_cmd = [godot, "--path", video_proj, "--fixed-fps", str(a.fps), "--disable-vsync", "--"] + \
        _qa_args(os.path.join(tmp, "qa_video"), a)
    env = os.environ.copy()
    env.update({
        "ANTHEM_RAW_OUT": video_mp4,
        "ANTHEM_RAW_FPS": str(a.fps),
        "ANTHEM_RAW_SIZE": f"{full_w}x{full_h}",
        "ANTHEM_RAW_PRESET": a.preset,
        "ANTHEM_RAW_CRF": str(a.crf),
        "ANTHEM_RAW_STATUS": status_path,
        "ANTHEM_QA_STILLS": "0",
    })
    env.pop("ANTHEM_AUDIO_ONLY", None)          # video pass must draw normally
    env["ANTHEM_SKIP_HERO"] = "1"               # anthem visual: hero3d/menu art unused (saves ~4.5 s startup)
    env_audio = os.environ.copy()
    env_audio["ANTHEM_QA_STILLS"] = "0"
    env_audio["ANTHEM_AUDIO_ONLY"] = "1"        # audio pass discards video: skip 3D/SubViewport drawing
    print(f"render (raw pipe): {full_w}x{full_h} @ {a.fps} fps, video pass + {audio_w}x{audio_h} audio pass in parallel",
          flush=True)
    fa = open(log_a, "wb")
    fv = open(log_v, "wb")
    try:
        pa = subprocess.Popen(audio_cmd, stdout=fa, stderr=subprocess.STDOUT, env=env_audio)
        pv = subprocess.Popen(video_cmd, stdout=fv, stderr=subprocess.STDOUT, env=env)
        rv = pv.wait()
        tv = time.time() - t0
        ra = pa.wait()
        ta = time.time() - t0
    finally:
        fa.close()
        fv.close()
    if ra != 0:
        print(_tail(log_a))
        raise SystemExit(f"audio pass failed: exit {ra} (log {log_a})")
    if rv != 0:
        print(_tail(log_v))
        raise SystemExit(f"video pass failed: exit {rv} (log {log_v})")
    status = {}
    if os.path.exists(status_path):
        try:
            status = json.load(open(status_path, encoding="utf-8"))
        except Exception:
            status = {}
    if status.get("ffmpeg_exit") != 0 or int(status.get("frames", 0)) <= 0:
        print(_tail(log_v))
        raise SystemExit(f"raw video recorder failed: status={status} (log {log_v})")
    try:
        audio_log = open(log_a, encoding="utf-8", errors="replace").read()
        m = re.search(r"(\d+) frames at \d+ FPS", audio_log)
        audio_frames = int(m.group(1)) if m else -1
    except OSError:
        audio_frames = -1
    if audio_frames > 0 and audio_frames != int(status.get("frames", 0)):
        print(f"render: WARNING audio frames {audio_frames} != video frames {status.get('frames')}; mux uses -shortest",
              flush=True)
    print(f"passes done in {max(tv, ta):.1f}s (video {tv:.1f}s, audio {ta:.1f}s, {status.get('frames')} frames), muxing…",
          flush=True)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-i", video_mp4, "-i", audio_avi,
           "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
           "-movflags", "+faststart", out]
    rc = subprocess.run(cmd).returncode
    if rc != 0:
        raise SystemExit(f"ffmpeg mux failed: {rc}")
    t2 = time.time()
    print(f"rendered {out} in {t2 - t0:.1f}s total "
          f"({os.path.getsize(out) / 1e6:.1f} MB, preset {a.preset} crf {a.crf}, fps {a.fps}, method raw)",
          flush=True)
    return t2 - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", nargs="?", default="fail", choices=["fail", "kill"])
    ap.add_argument("out", nargs="?", default=None)
    ap.add_argument("--method", choices=["raw", "movie"], default="raw",
                    help="raw = parallel raw-pipe recorder + low-res audio pass (default, ~29 s); "
                         "movie = old MovieMaker AVI + ffmpeg (~52 s)")
    ap.add_argument("--fps", type=int, default=24, choices=[15, 20, 24, 25, 30, 48, 60],
                    help="movie fps (default 24; 30 = old default; 15/20 = quick rough previews)")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--kill-delay", type=float, default=1.2)
    ap.add_argument("--preset", default="veryfast", help="x264 preset (default veryfast)")
    ap.add_argument("--crf", default="17")
    ap.add_argument("--keep-avi", "--keep-temp", dest="keep_avi", action="store_true",
                    help="keep the temporary AVI/intermediate files and temp projects")
    a = ap.parse_args()
    out = os.path.abspath(a.out or os.path.join(REPO, "preview", f"anthem_{a.mode}.mp4"))
    tmp = tempfile.mkdtemp(prefix=f"anthem_render_{a.mode}_",
                           dir=os.path.join(os.environ.get("TEMP", "."), "opencode"))
    godot = find_godot()
    ok = False
    try:
        if a.method == "raw":
            _run_raw(a, tmp, out, godot)
        else:
            _run_movie(a, tmp, out, godot)
        ok = True
    finally:
        if a.keep_avi:
            print("kept", tmp, flush=True)
        else:
            # Logs survive only when the render failed (unless --keep-avi).
            if not ok:
                print("logs in", tmp, flush=True)
            else:
                shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

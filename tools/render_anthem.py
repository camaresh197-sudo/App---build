"""Fast QA render of the Trump anthem level (dead/face-shot or kill/helicopter ending).

Wraps the two verified steps:
  1. Godot Movie Maker: 1544x720 MJPEG AVI with --disable-vsync (~90% real-time at 30 fps; 24 fps frames are
     cheaper, so 24 fps completes faster and is standard cinema cadence).
  2. ffmpeg: libx264 -preset veryfast -crf 17 + AAC 192k, faststart (7 s at 24 fps for the 47 s clip).
The 140 fps QA headroom is not a target and does not affect Movie Maker speed; 100 fps would be plenty.

Usage:
  python tools/render_anthem.py [fail|kill] [out.mp4] [--fps 24] [--speed 1.0] [--kill-delay 1.2]
                                [--preset veryfast] [--crf 17] [--keep-avi]
Defaults: mode fail, out preview/anthem_<mode>.mp4, fps 24 (use 30 for 30 fps; 15/20 for quick rough previews).
Kill mode needs kill_delay (seconds of finding the shooter before the QA taps him; 1.2). Requires godot on PATH
or in the default Godot 4.6.3 install path (or GODOT env var), ffmpeg on PATH.
"""
import os, sys, time, shutil, tempfile, subprocess, argparse

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_GODOT = r"C:\Users\Camden\AppData\Local\Programs\Godot\4.6.3\Godot_v4.6.3-stable_win64_console.exe"


def find_godot():
    for p in (os.environ.get("GODOT"), DEFAULT_GODOT, shutil.which("godot"), shutil.which("godot4")):
        if p and os.path.exists(p):
            return p
    raise SystemExit("godot executable not found (set GODOT=...)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", nargs="?", default="fail", choices=["fail", "kill"])
    ap.add_argument("out", nargs="?", default=None)
    ap.add_argument("--fps", type=int, default=24, choices=[15, 20, 24, 25, 30, 48, 60],
                    help="movie fps (default 24; 30 = old default; 15/20 = quick rough previews)")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--kill-delay", type=float, default=1.2)
    ap.add_argument("--preset", default="veryfast", help="x264 preset (default veryfast; medium took 71 s)")
    ap.add_argument("--crf", default="17")
    ap.add_argument("--keep-avi", action="store_true")
    a = ap.parse_args()
    out = os.path.abspath(a.out or os.path.join(REPO, "preview", f"anthem_{a.mode}.mp4"))
    tmp = tempfile.mkdtemp(prefix=f"anthem_render_{a.mode}_", dir=os.path.join(os.environ.get("TEMP", "."), "opencode"))
    avi = os.path.join(tmp, "anthem.avi")
    qa = os.path.join(tmp, "qa")
    godot = find_godot()
    t0 = time.time()
    gargs = [godot, "--path", os.path.join(REPO, "godot", "hula"), "--write-movie", avi,
             "--fixed-fps", str(a.fps), "--disable-vsync", "--", qa, "0", "anthem", a.mode, str(a.speed)]
    if a.mode == "kill":
        gargs.append(str(a.kill_delay))
    print("render:", " ".join(gargs), flush=True)
    log = os.path.join(tmp, "godot.log")
    with open(log, "wb") as lf:
        rc = subprocess.run(gargs, stdout=lf, stderr=subprocess.STDOUT).returncode
    if rc != 0:
        print(open(log, encoding="utf-8", errors="replace").read()[-3000:])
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
    print(f"encoded {out} in {t2 - t1:.1f}s ({os.path.getsize(out) / 1e6:.1f} MB, preset {a.preset} crf {a.crf})", flush=True)
    if not a.keep_avi:
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        print("kept", tmp, flush=True)
    print(f"total {t2 - t0:.1f}s")


if __name__ == "__main__":
    main()

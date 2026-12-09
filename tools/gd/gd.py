"""gd: Wren's one Godot CLI. Each common job is one line and prints only the result and real errors
(Godot's sound-driver, V-Sync and shutdown noise is dropped). Pictures for my own checks are 300 px wide;
--big keeps them full size for sending to the user.

    python3 tools/gd/gd.py setup                    # Godot 4.6.3 (the version the project pins), once per sandbox
    python3 tools/gd/gd.py import                   # --import (always before a run after pulling or exporting)
    python3 tools/gd/gd.py smoke                    # the pre-push smoke test; prints OK or the SCRIPT ERROR lines
    python3 tools/gd/gd.py views GESTURE [TIME]     # front, side, back, three-quarter -> one sheet
    python3 tools/gd/gd.py portrait [EXPR]          # the HUD face close-up (hat off)
    python3 tools/gd/gd.py face EXPR[,EXPR] [YAWS]  # expressions held 1 s each (yaws: 0,0.6,1.57) -> one sheet
    python3 tools/gd/gd.py poses OUT.json [GESTURES] [FRAMES] [FPS]   # dance poses for wb.py sweep
    python3 tools/gd/gd.py gameface OUT.glb         # the code-drawn face for tools/wb/gameface_merge.py
    python3 tools/gd/gd.py run -- ARGS...           # any shotter mode, filtered
Common options: --big (full-size pictures), --out DIR (default /home/claude/out/gd), --log (print everything).
"""
import argparse, glob, os, re, shutil, subprocess, sys, tempfile, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROJ = os.path.join(ROOT, "godot", "hula")
VER = "4.6.3"
HOME_BIN = os.path.expanduser(f"~/godot/Godot_v{VER}-stable_linux.x86_64")
URL = f"https://github.com/godotengine/godot/releases/download/{VER}-stable/Godot_v{VER}-stable_linux.x86_64.zip"
NOISE = re.compile(r"ALSA lib|audio_driver_alsa|All audio drivers failed|audio_server\.cpp|V-Sync|gl_manager_x11|"
                   r"PagedAllocator|^\s*at: |^Godot Engine v|^OpenGL API|^\s*$|rng seed|^hero3d: (rig from|mouth line)|"
                   r'Condition "status < 0" is true\. Returning: ERR_CANT_OPEN|ObjectDB instances leaked|resources still in use|'
                   r"Leaked instance|^\s+\[\d+\]")


def godot():
    for p in (os.environ.get("GODOT", ""), HOME_BIN, shutil.which("godot") or ""):
        if p and os.path.exists(p):
            return p
    sys.exit("gd: no Godot here; run: python3 tools/gd/gd.py setup")


def cmd_setup(a):
    if os.path.exists(HOME_BIN):
        print(f"Godot {VER}: {HOME_BIN}"); return
    os.makedirs(os.path.dirname(HOME_BIN), exist_ok=True)
    z = os.path.join(tempfile.mkdtemp(), "g.zip")
    urllib.request.urlretrieve(URL, z)
    zipfile.ZipFile(z).extractall(os.path.dirname(HOME_BIN))
    os.chmod(HOME_BIN, 0o755)
    print(f"Godot {VER}: {HOME_BIN}")


def run(args, display=False, env=None, show=None, timeout=600):
    cmd = [godot(), "--path", PROJ] + args
    if display:
        cmd = ["xvfb-run", "-a"] + cmd[:3] + ["--rendering-driver", "opengl3"] + cmd[3:]
    else:
        cmd = cmd[:1] + ["--headless"] + cmd[1:]
    e = dict(os.environ, **(env or {}))
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e)
        out, code = p.stdout + p.stderr, p.returncode
    except subprocess.TimeoutExpired as t:
        out, code = ((t.stdout or b"").decode() if isinstance(t.stdout, bytes) else (t.stdout or "")), "timeout"
    lines = out.splitlines()
    if A.log:
        print(out); return lines, code
    keep = [l for l in lines if not NOISE.search(l)]
    if show:
        keep = [l for l in keep if re.search(show, l)]
    for l in keep[-12:]:
        print(l[:240])
    if code not in (0,):
        print(f"gd: exit {code}")
    return lines, code


def shrink_sheet(paths, out, width):
    """Scale each picture to `width` px and lay them side by side (about 500 tokens for four at 300 px)."""
    try:
        from PIL import Image
    except ImportError:
        print("gd: no PIL here, pictures left full size:", *paths); return
    ims = [Image.open(p).convert("RGB") for p in paths]
    ims = [im.resize((width, round(im.height * width / im.width))) for im in ims] if width else ims
    h = max(im.height for im in ims)
    sheet = Image.new("RGB", (sum(im.width for im in ims), h), (40, 40, 40))
    x = 0
    for im in ims:
        sheet.paste(im, (x, 0)); x += im.width
    sheet.save(out)
    print(f"sheet {out} ({sheet.width}x{sheet.height})")


def outdir(name):
    d = os.path.join(A.out, name); os.makedirs(d, exist_ok=True)
    for f in glob.glob(os.path.join(d, "*.png")):
        os.remove(f)
    return d


def cmd_import(a):
    lines, code = run(["--import"], show=r"ERROR|SCRIPT|error", timeout=900)
    if code == 0:
        print("import ok")


def cmd_smoke(a):
    lines, code = run(["--quit-after", "120", "--", "--smoke"], show=r"SCRIPT ERROR|ERROR|smoke")
    bad = [l for l in lines if "SCRIPT ERROR" in l]
    print("smoke OK" if code == 0 and not bad else f"smoke FAILED ({len(bad)} SCRIPT ERROR lines)")


def cmd_views(a):
    d = outdir("views")
    run(["--", d, "0", "views", a.gesture] + ([a.time] if a.time else []), display=True, show=r"ERROR")
    shots = sorted(glob.glob(os.path.join(d, "v*.png")))
    if shots:
        shrink_sheet(shots, os.path.join(A.out, f"views_{a.gesture}.png"), 0 if A.big else 300)
    else:
        print("gd: no pictures written")


def cmd_portrait(a):
    d = outdir("portrait"); p = os.path.join(d, "portrait.png")
    run(["--", p, "30", "portrait"] + ([a.expr] if a.expr else []), display=True, show=r"ERROR")
    if os.path.exists(p):
        shrink_sheet([p], os.path.join(A.out, f"portrait_{a.expr or 'default'}.png"), 0 if A.big else 300)


def cmd_face(a):
    d = outdir("face")
    run(["--", d, "0", "face", a.exprs] + ([a.yaws] if a.yaws else []), display=True, show=r"ERROR", timeout=900)
    shots = sorted(glob.glob(os.path.join(d, "*.png")))
    if shots:
        shrink_sheet(shots, os.path.join(A.out, f"face_{a.exprs.replace(',', '-')}.png"), 0 if A.big else 300)


def cmd_poses(a):
    spec = " ".join([os.path.abspath(a.out_json)] + [x for x in (a.gestures, a.frames, a.fps) if x])
    run(["-s", os.path.join(ROOT, "tools/wb/posedump.gd")], display=True, env={"POSEDUMP": spec},
        show=r"posedump: wrote|ERROR")


def cmd_gameface(a):
    run(["-s", os.path.join(ROOT, "tools/wb/gameface.gd")], display=True, env={"GAMEFACE": os.path.abspath(a.out_glb)},
        show=r"gameface:|SCRIPT ERROR")


def cmd_listen(a):
    """A song as an .ogg you can play: frame-locked (movie mode), so the timing is the game's, not the harness's."""
    tmp = os.path.join(tempfile.mkdtemp(), "listen.avi")
    run(["--resolution", "64x64", "--write-movie", tmp, "--fixed-fps", "60",
         "--script", os.path.join(ROOT, "tools/gd/listen.gd"), "--", a.track, a.secs] + (["novox"] if a.novox else []),
        display=True, show=r"SCRIPT ERROR", timeout=max(600, int(float(a.secs) * 6)))
    out = os.path.abspath(a.out_ogg)
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-vn", "-c:a", "libvorbis", "-q:a", "5", out])
    shutil.rmtree(os.path.dirname(tmp), ignore_errors=True)  # the movie is ~110 MB a minute; it used to pile up in /tmp
    print(f"listen: {out}" if r.returncode == 0 and os.path.exists(out) else "listen: no audio written")


def cmd_run(a):
    run(["--"] + a.rest, display=not a.headless, show=a.show)


def main():
    global A
    p = argparse.ArgumentParser(prog="gd")
    p.add_argument("--big", action="store_true"); p.add_argument("--log", action="store_true")
    p.add_argument("--out", default="/home/claude/out/gd")
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("setup"); s.add_parser("import"); s.add_parser("smoke")
    q = s.add_parser("views"); q.add_argument("gesture"); q.add_argument("time", nargs="?")
    q = s.add_parser("portrait"); q.add_argument("expr", nargs="?")
    q = s.add_parser("face"); q.add_argument("exprs"); q.add_argument("yaws", nargs="?")
    q = s.add_parser("poses"); q.add_argument("out_json"); q.add_argument("gestures", nargs="?")
    q.add_argument("frames", nargs="?"); q.add_argument("fps", nargs="?")
    q = s.add_parser("gameface"); q.add_argument("out_glb")
    q = s.add_parser("listen"); q.add_argument("track"); q.add_argument("secs"); q.add_argument("out_ogg")
    q.add_argument("--novox", action="store_true", help="mute the sung vocals (backing track only)")
    q = s.add_parser("run"); q.add_argument("--headless", action="store_true"); q.add_argument("--show")
    q.add_argument("rest", nargs=argparse.REMAINDER)
    argv = sys.argv[1:]
    flags = [x for x in argv if x in ("--big", "--log")]       # global flags work anywhere on the line
    rest = [x for x in argv if x not in ("--big", "--log")]
    A = p.parse_args(flags + rest)
    if A.cmd == "run" and A.rest and A.rest[0] == "--":
        A.rest = A.rest[1:]
    os.makedirs(A.out, exist_ok=True)
    globals()["cmd_" + A.cmd](A)


A = None
if __name__ == "__main__":
    main()

"""Build a smash-ready fighter from one 3D model, in one command.

Runs the whole pipeline:
  1. Blender quickrig (headless, held by the shared heavy-job lock): rig + weights +
     fight frame normalisation + GLB checks, installed into the Godot fight project
     (art/<key>.glb, rig_<key>.gd, moves_<key>.gd, frames_<key>.tres, attacks/<key>/*,
     roster.gd entry).
  2. Godot headless import (extracts the GLB's textures).
  3. Probes his materials/albedo maps, adds his cloth colours to tools/jake_fight/dye.py,
     writes DYED/outfit() into rig_<key>.gd and generates the dyed skins
     (art/fight/skins/<key>_<mat>_1..5.webp).
  4. Renders his lobby portrait (art/fight/portraits/<key>.png) with the game's own
     `portraits` QA mode, then imports again.

Usage (from the repo root, plain Python - not inside Blender):
  python tools/quickrig/make_fighter.py <model.glb|.blend> <key> --game <godot/hula>
         [--display "DISPLAY NAME"] [--landmarks FILE] [--out-dir DIR]
         [--dye-hue LO,HI] [--dye-sat S] [--dye-light L] [--no-dye]
         [--no-portrait] [--no-import] [--force] [--blender PATH] [--godot PATH]
         [--no-render] [--keep-blend] [--organic auto|heat|distance] [--fight-scale S]
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import fight  # noqa: E402


def log(msg):
    print("MAKE_FIGHTER " + msg)
    sys.stdout.flush()


# ---------------------------------------------------------------- tool lookup
def _glob_first(patterns):
    for pat in patterns:
        hits = sorted(glob.glob(pat), reverse=True)
        if hits:
            return hits[0]
    return None


def find_blender(arg):
    if arg:
        return arg
    if os.environ.get("BLENDER"):
        return os.environ["BLENDER"]
    win = _glob_first([
        os.path.join(REPO, "..", "sandbox", "blender", "*", "blender.exe"),
        os.path.join(REPO, "sandbox", "blender", "*", "blender.exe"),
        r"C:\Users\Camden\Documents\Default Project\sandbox\blender\*\blender.exe",
    ])
    return win or shutil.which("blender")


def find_godot(arg):
    if arg:
        return arg
    if os.environ.get("GODOT"):
        return os.environ["GODOT"]
    hits = _glob_first([
        os.path.join(REPO, "..", "sandbox", "godot", "Godot_v*_console.exe"),
        os.path.join(REPO, "..", "sandbox", "godot", "Godot_v*.exe"),
        os.path.join(REPO, "sandbox", "godot", "Godot_v*_console.exe"),
        r"C:\Users\Camden\Documents\Default Project\sandbox\godot\Godot_v*_console.exe",
    ])
    if hits:
        return hits
    which = shutil.which("godot") or shutil.which("godot4")
    return which


# ---------------------------------------------------------------- heavy lock
def _pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class HeavyLock:
    def __init__(self, timeout=1800):
        base = os.environ.get("TEMP") or os.environ.get("TMP") or tempfile.gettempdir()
        self.path = os.path.join(base, "opencode", "heavy.lock")
        self.timeout = timeout

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        deadline = time.time() + self.timeout
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    with open(self.path, "r", encoding="utf-8", errors="ignore") as fh:
                        pid = int(fh.read().strip() or "0")
                except Exception:
                    pid = 0
                if pid and not _pid_alive(pid):
                    try:
                        os.remove(self.path)
                    except OSError:
                        pass
                    continue
                if time.time() > deadline:
                    raise SystemExit("make_fighter: timed out waiting for heavy.lock")
                time.sleep(2)

    def __exit__(self, *exc):
        try:
            os.remove(self.path)
        except OSError:
            pass


# ---------------------------------------------------------------- godot helpers
def godot_import(godot, game, timeout=900):
    log("godot import ...")
    p = subprocess.run([godot, "--headless", "--path", game, "--import"],
                       capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        tail = ((p.stdout or "") + (p.stderr or ""))[-500:]
        log("WARNING: godot --import exited with %d: %s" % (p.returncode, tail.strip()))
    return p.returncode


PROBE_GD = '''extends SceneTree
func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var key: String = args[0] if args.size() > 0 else ""
	var ps = load("res://art/%s.glb" % key)
	var out := {}
	if ps != null:
		var inst = ps.instantiate()
		for n in inst.find_children("*", "MeshInstance3D", true, false):
			var mi := n as MeshInstance3D
			if mi.mesh == null:
				continue
			for s in mi.mesh.get_surface_count():
				var m = mi.mesh.surface_get_material(s)
				if m is BaseMaterial3D:
					var nm: String = m.resource_name
					var tex := ""
					if m.albedo_texture and m.albedo_texture.resource_path != "":
						tex = m.albedo_texture.resource_path
					if nm == "":
						nm = "mat%d" % s
					if not out.has(nm):
						out[nm] = {"tex": tex, "surfaces": 0}
					out[nm]["surfaces"] += 1
		inst.free()
	print("QRPROBE ", JSON.stringify(out))
	quit()
'''


def probe_materials(godot, game, key):
    """Load art/<key>.glb in Godot and return {material_name: {tex, surfaces}}."""
    probe = os.path.join(game, "_qr_probe.gd")
    with open(probe, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(PROBE_GD)
    try:
        p = subprocess.run([godot, "--headless", "--path", game, "-s", "res://_qr_probe.gd", "--", key],
                           capture_output=True, text=True, timeout=180)
        for line in (p.stdout or "").splitlines():
            if line.startswith("QRPROBE "):
                return json.loads(line[len("QRPROBE "):])
        log("probe returned no data: " + ((p.stdout or "") + (p.stderr or ""))[-400:])
        return {}
    finally:
        try:
            os.remove(probe)
        except OSError:
            pass


def render_portrait(godot, game, key):
    """Run the game's portraits QA mode (needs a display) for just this fighter."""
    out = os.path.join(tempfile.gettempdir(), "opencode", "qr_portrait_tmp")
    os.makedirs(out, exist_ok=True)
    dst = os.path.join(game, "art", "fight", "portraits", key + ".png")
    before = os.path.getmtime(dst) if os.path.exists(dst) else 0.0
    log("rendering lobby portrait (windowed Godot) ...")
    p = subprocess.run([godot, "--path", game, "--rendering-method", "gl_compatibility",
                        "--fixed-fps", "60", "--", out, "0", "fight", "portraits", key],
                       capture_output=True, text=True, timeout=300)
    if p.returncode != 0 or not os.path.exists(dst) or os.path.getmtime(dst) <= before:
        tail = ((p.stdout or "") + (p.stderr or ""))[-500:]
        log("WARNING: portrait render did not produce %s (rc=%d): %s" % (dst, p.returncode, tail.strip()))
        return None
    log("portrait -> " + dst)
    return dst


# ---------------------------------------------------------------- dye helpers
def matkey_of(name):
    k = "".join(c if (c.isalnum() or c == "_") else "_" for c in name)
    k = k.strip("_") or "mat"
    return k.lower()


def _pixels(path):
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((256, 256))
    return np.asarray(im).astype(np.float32) / 255.0


def _hsv(a):
    import numpy as np
    mx = a.max(-1); mn = a.min(-1); d = mx - mn
    q = np.where(d > 0, d, 1)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / q) % 6,
                 np.where(mx == g, (b - r) / q + 2, (r - g) / q + 4)) * 60 * (d > 0)
    return h, d / np.where(mx > 0, mx, 1), mx


def auto_dye_range(tex_paths, sat=0.5):
    """Dominant cloth hue over all albedo maps -> (lo, hi) degrees around the peak."""
    import numpy as np
    hs, ss, vs = [], [], []
    for p in tex_paths:
        a = _pixels(p)
        h, s, v = _hsv(a)
        h = h[(s > sat) & (v > 0.15)]
        hs.append(h)
    if not hs:
        return None
    h = np.concatenate(hs)
    if h.size < 16:
        return None
    hist, edges = np.histogram(h, bins=36, range=(0, 360))
    i = int(np.argmax(hist))
    center = edges[i] + 5.0
    return (int(round((center - 15.0) % 360)), int(round((center + 9.0) % 360)))


def write_rig(game, key, meta, dyed):
    """(Re)write scripts/fight/rig_<key>.gd with or without the DYED block."""
    rig_path = os.path.join(game, "scripts", "fight", "rig_%s.gd" % key)
    with open(rig_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(fight.rig_script_text(key, meta, dyed=dyed))
    return rig_path


def write_face_masks(blender, glb, dye_path, key, dye_mats):
    """tools/jake_fight/keep/KEY_MAT.png, white over his face, so no colour swap repaints lips or skin."""
    import glob
    from PIL import Image, ImageDraw, ImageFilter
    exe = find_blender(blender)
    tmp = os.path.join(tempfile.gettempdir(), "qr_face_%s.json" % key)
    subprocess.run([exe, "--background", "--python", os.path.join(HERE, "faceuv.py"), "--", glb, tmp],
                   capture_output=True, timeout=300)
    if not os.path.isfile(tmp):
        log("WARNING: face mask not made; colour swaps may tint the face")
        return
    with open(tmp, encoding="utf-8") as fh:
        polys = json.load(fh)
    os.remove(tmp)
    keep = os.path.join(os.path.dirname(dye_path), "keep")
    for old in glob.glob(os.path.join(keep, key + "_*.png")):
        os.remove(old)
    for mk, (name, _rel, _abs) in dye_mats.items():
        if not polys.get(name):
            continue
        im = Image.new("L", (1024, 1024), 0)
        d = ImageDraw.Draw(im)
        for uv in polys[name]:
            d.polygon([(u * 1023, (1.0 - v) * 1023) for u, v in uv], fill=255, outline=255)
        os.makedirs(keep, exist_ok=True)
        im.filter(ImageFilter.MaxFilter(5)).save(os.path.join(keep, "%s_%s.png" % (key, mk)), optimize=True)


# ---------------------------------------------------------------- main
def parse_args():
    p = argparse.ArgumentParser(prog="make_fighter.py",
                                description="Build a smash-ready fighter from a 3D model in one command.")
    p.add_argument("src", help="input model (.glb/.gltf/.blend)")
    p.add_argument("key", help="fighter key (lowercase letters/digits/_, 2-16 chars), e.g. autori")
    p.add_argument("--display", default=None, help="display name on the roster panels (default: KEY in caps)")
    p.add_argument("--game", default=os.environ.get("FIGHT_GAME") or os.path.join(REPO, "godot", "hula"),
                   help="Godot fight project dir (the one with scripts/fight/rig_glb.gd)")
    p.add_argument("--out-dir", default=None, help="quickrig output dir (default preview/<key>_smash/rig)")
    p.add_argument("--landmarks", default=None, help="joint override JSON for quickrig")
    p.add_argument("--fight-scale", type=float, default=None, help="force a uniform scale on the fight model")
    p.add_argument("--organic", choices=["auto", "heat", "distance"], default="auto")
    p.add_argument("--no-render", action="store_true", help="skip the quickrig preview render")
    p.add_argument("--keep-blend", action="store_true")
    p.add_argument("--force", action="store_true", help="overwrite an existing fighter with the same key")
    p.add_argument("--blender", default=None, help="Blender executable (else $BLENDER or sandbox/blender)")
    p.add_argument("--godot", default=None, help="Godot console executable (else $GODOT or sandbox/godot)")
    p.add_argument("--no-import", action="store_true", help="skip every Godot step (files only)")
    p.add_argument("--no-dye", action="store_true", help="skip the dyed cloth colours/skins")
    p.add_argument("--paint-sides", action="store_true", help="repaint both sides of the head")
    p.add_argument("--heal-seams", action="store_true", help="repaint dark smears on sleeves and shoulders")
    p.add_argument("--no-portrait", action="store_true", help="skip the lobby portrait render")
    p.add_argument("--quick", action="store_true",
                   help="fast rebuild check: implies --no-dye --no-portrait (one Godot import only)")
    p.add_argument("--dye-hue", default=None, metavar="LO,HI",
                   help="cloth hue window in degrees (default: auto from the albedo maps)")
    p.add_argument("--dye-sat", type=float, default=0.5, help="minimum saturation to count as cloth (0.5)")
    p.add_argument("--dye-light", type=float, default=1.0, help="brightness multiplier for the dyed cloth (1.0)")
    return p.parse_args()


def main():
    args = parse_args()
    t0 = time.time()
    if args.quick:
        args.no_dye = True
        args.no_portrait = True
    key = fight.valid_key(args.key)
    src = os.path.abspath(args.src)
    game = os.path.abspath(args.game)
    if not os.path.isfile(src):
        raise SystemExit("make_fighter: model not found: " + src)
    if not os.path.isfile(os.path.join(game, "scripts", "fight", "rig_glb.gd")):
        raise SystemExit("make_fighter: not a fight project (no scripts/fight/rig_glb.gd): " + game)
    display = args.display or key.upper()
    out_dir = os.path.abspath(args.out_dir or os.path.join(REPO, "preview", key + "_smash", "rig"))
    os.makedirs(out_dir, exist_ok=True)

    roster_path = os.path.join(game, "scripts", "fight", "roster.gd")
    with open(roster_path, "r", encoding="utf-8", newline="") as fh:
        roster_txt = fh.read()
    already = ('"%s":' % key) in roster_txt
    if already and not args.force:
        raise SystemExit("make_fighter: fighter '%s' already installed in %s (use --force)" % (key, game))

    blender = find_blender(args.blender)
    if not blender:
        raise SystemExit("make_fighter: Blender not found (pass --blender or set BLENDER)")
    godot = None
    if not args.no_import:
        godot = find_godot(args.godot)
        if not godot:
            raise SystemExit("make_fighter: Godot not found (pass --godot or set GODOT; or --no-import)")

    # 1. Blender quickrig + base install (glb, rig, moves, frames, attacks, roster)
    rig_path = os.path.join(game, "scripts", "fight", "rig_%s.gd" % key)
    prev_rig = None
    if args.no_dye and os.path.isfile(rig_path):
        with open(rig_path, "r", encoding="utf-8", newline="") as fh:
            prev_rig = fh.read()
        if "func outfit(" not in prev_rig:
            prev_rig = None
    cmd = [blender, "--background", "--factory-startup", "--python",
           os.path.join(HERE, "quickrig.py"), "--",
           src, out_dir, "--fight", key, "--name", key, "--fight-name", display,
           "--game", game, "--organic", args.organic]
    if args.landmarks:
        cmd += ["--landmarks", os.path.abspath(args.landmarks)]
    if args.fight_scale is not None:
        cmd += ["--fight-scale", str(args.fight_scale)]
    if args.no_render:
        cmd += ["--no-render"]
    if args.keep_blend:
        cmd += ["--keep-blend"]
    if args.force:
        cmd += ["--force"]
    if args.paint_sides:
        cmd += ["--paint-sides"]
    if args.heal_seams:
        cmd += ["--heal-seams"]
    log("blender quickrig (%s -> %s)" % (key, out_dir))
    with HeavyLock():
        rc = subprocess.run(cmd).returncode
    if rc != 0:
        raise SystemExit("make_fighter: blender quickrig failed (rc=%d)" % rc)
    fmeta_path = os.path.join(out_dir, key + "_fight.json")
    if not os.path.isfile(fmeta_path):
        raise SystemExit("make_fighter: quickrig did not write " + fmeta_path)
    with open(fmeta_path, "r", encoding="utf-8") as fh:
        meta = json.load(fh)
    if not meta.get("glb_ok"):
        raise SystemExit("make_fighter: fight GLB check failed (see %s_report.json)" % os.path.join(out_dir, key))
    glb_in_game = os.path.join(game, "art", key + ".glb")
    if not os.path.isfile(glb_in_game):
        raise SystemExit("make_fighter: install failed (no art/%s.glb)" % key)
    if prev_rig is not None:
        # the dye pass is what normally rewrites the DYED/outfit() block into the rig;
        # a --quick/--no-dye rebuild must keep the one already in the project
        kept = False
        for rp in (rig_path, os.path.join(out_dir, "rig_%s.gd" % key)):
            cur = ""
            if os.path.isfile(rp):
                with open(rp, "r", encoding="utf-8", newline="") as fh:
                    cur = fh.read()
            if "func outfit(" not in cur:
                with open(rp, "w", encoding="utf-8", newline="") as fh:
                    fh.write(prev_rig)
                kept = True
        if kept:
            log("kept existing rig_%s.gd DYED/outfit() block (dye pass skipped)" % key)
    log("installed base fighter files: art/%s.glb, rig_%s.gd, moves_%s.gd, frames_%s.tres, attacks/%s/*, roster.gd"
        % (key, key, key, key, key))

    if args.no_import:
        log("skipped Godot steps (--no-import); run godot --headless --path %s --import" % game)
        return

    # 2. first import: Godot extracts the GLB's embedded textures
    godot_import(godot, game)

    # 3. dye: probe materials, patch dye.py, add DYED/outfit() to the rig, make the skins
    skins = []
    if not args.no_dye:
        mats = probe_materials(godot, game, key)
        dye_mats = {}
        albedo_paths = []
        for name, info in sorted(mats.items()):
            if name.startswith("hand_skin"):
                continue        # hands.swap's skin: borrows the face texture and must never be dyed
            tex = (info or {}).get("tex", "")
            if not tex.startswith("res://"):
                continue
            rel = tex[len("res://"):]
            absp = os.path.join(game, rel)
            if not os.path.isfile(absp):
                continue
            mk = matkey_of(name)
            while mk in dye_mats and dye_mats[mk][1] != name:
                mk += "_"
            dye_mats[mk] = (name, rel, absp)
            albedo_paths.append(absp)
        if not dye_mats:
            log("no albedo textures found on %s.glb; skipping dye colours" % key)
        else:
            hue = None
            if args.dye_hue:
                lo, hi = [float(x) for x in args.dye_hue.replace(" ", "").split(",")]
                hue = (int(round(lo)), int(round(hi)))
            else:
                hue = auto_dye_range(albedo_paths, sat=args.dye_sat)
            if not hue:
                log("could not auto-detect a cloth hue; skipping dye colours (use --dye-hue LO,HI)")
            else:
                dyed = {mk: [name] for mk, (name, rel, absp) in dye_mats.items()}
                jobs = [(key, mk, rel, hue, args.dye_sat, args.dye_light)
                        for mk, (name, rel, absp) in dye_mats.items()]
                dye_path = fight.dye_py_path(game)
                if not os.path.isfile(dye_path):
                    log("WARNING: %s missing; wrote DYED but could not generate skins" % dye_path)
                else:
                    fight.patch_dye_py(dye_path, jobs, log=log)
                    write_face_masks(args.blender, glb_in_game, dye_path, key, dye_mats)
                    write_rig(game, key, meta, dyed)
                    # keep the copy in out_dir in sync
                    with open(os.path.join(out_dir, "rig_%s.gd" % key), "w", encoding="utf-8", newline="\n") as fh:
                        fh.write(fight.rig_script_text(key, meta, dyed=dyed))
                    log("dye hue %s sat %.2f for materials %s" % (hue, args.dye_sat, ", ".join(sorted(v[0] for v in dye_mats.values()))))
                    p = subprocess.run([sys.executable, dye_path, key], cwd=game, capture_output=True, text=True,
                                       timeout=300)
                    if p.returncode != 0:
                        log("WARNING: dye.py failed: " + ((p.stdout or "") + (p.stderr or ""))[-400:])
                    else:
                        sk_dir = os.path.join(game, "art", "fight", "skins")
                        skins = sorted(os.path.basename(f) for f in glob.glob(os.path.join(sk_dir, key + "_*.webp")))
                        log("dyed skins: %d file(s) in art/fight/skins" % len(skins))
                    godot_import(godot, game)

    # 4. lobby portrait + final import
    portrait = False
    if not args.no_portrait:
        if render_portrait(godot, game, key):
            portrait = True
            godot_import(godot, game)
        else:
            log("portrait skipped/failed (re-run with a display or make it by hand: godot --path %s -- <out> 0 fight portraits %s)" % (game, key))

    log("DONE %s in %.0fs - art/%s.glb, rig_/moves_/frames_/attacks, roster '%s', %d skin(s)%s"
        % (key, time.time() - t0, key, display, len(skins), ", portrait" if portrait else ""))
    log("next: run the fight and pick %s in the lobby (or use a per-fighter QA mode)" % display)


if __name__ == "__main__":
    main()

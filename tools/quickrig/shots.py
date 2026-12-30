"""Batch screenshot runner for quickrig fighters (face QA in ~10 s, not minutes).

    python tools/quickrig/shots.py autori
    python tools/quickrig/shots.py autori --out E:/autori_work/shots --faces calm,yell,pain
    python tools/quickrig/shots.py jeff --game path/to/godot/hula

Copies shots.gd into the game project, runs Godot windowed (gl_compatibility),
deletes the temp script and tiles the PNGs into <out>_sheet.png with tools/sheet.py.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from make_fighter import find_godot  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("key", help="fighter key whose scripts/fight/rig_<key>.gd extends rig_glb.gd")
    ap.add_argument("--game", default=os.path.join(REPO, "godot", "hula"), help="Godot fight project folder")
    ap.add_argument("--out", default=None, help="output folder (default: <temp>/opencode/qr_shots/<key>)")
    ap.add_argument("--faces", default="", help="comma list of face names (default: all FACES keys)")
    ap.add_argument("--godot", default=None, help="Godot executable (else $GODOT / sandbox lookup)")
    ap.add_argument("--no-sheet", action="store_true", help="skip the tiled contact sheet")
    a = ap.parse_args()
    game = os.path.abspath(a.game)
    if not os.path.isfile(os.path.join(game, "scripts", "fight", "rig_%s.gd" % a.key)):
        raise SystemExit("shots: no scripts/fight/rig_%s.gd in %s" % (a.key, game))
    godot = find_godot(a.godot)
    if not godot:
        raise SystemExit("shots: Godot not found (pass --godot or set GODOT)")
    out = os.path.abspath(a.out or os.path.join(os.environ.get("TEMP", "."), "opencode", "qr_shots", a.key))
    os.makedirs(out, exist_ok=True)
    for old in glob.glob(os.path.join(out, "*.png")):
        os.remove(old)
    tmp = os.path.join(game, "_qr_shots.gd")
    shutil.copyfile(os.path.join(HERE, "shots.gd"), tmp)
    t0 = time.time()
    try:
        p = subprocess.run([godot, "--path", game, "--rendering-method", "gl_compatibility",
                            "--fixed-fps", "60", "--resolution", "520x520",
                            "-s", "res://_qr_shots.gd", "--", a.key, out, a.faces],
                           capture_output=True, text=True, timeout=300)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
        uid = tmp + ".uid"
        if os.path.exists(uid):
            os.remove(uid)
    lines = [l for l in (p.stdout or "").splitlines() if l.startswith("SHOTS")]
    for l in lines:
        print(l)
    pngs = sorted(glob.glob(os.path.join(out, "*.png")))
    print("shots: %d PNG in %.1fs -> %s" % (len(pngs), time.time() - t0, out))
    if p.returncode != 0 or not lines or not lines[-1].startswith("SHOTS DONE"):
        tail = ((p.stdout or "") + (p.stderr or ""))[-600:]
        print("shots: FAILED rc=%d\n%s" % (p.returncode, tail), file=sys.stderr)
        return 1
    if not a.no_sheet and pngs:
        sheet = out.rstrip(os.sep) + "_sheet.png"
        r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "sheet.py"), sheet, out],
                           capture_output=True, text=True)
        if r.returncode == 0 and os.path.isfile(sheet):
            print("shots: sheet -> " + sheet)
        else:
            print("shots: sheet skipped (" + ((r.stdout or "") + (r.stderr or "")).strip()[-200:] + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())

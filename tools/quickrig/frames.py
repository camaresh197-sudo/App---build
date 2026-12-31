"""Rebuild frames_<who>.tres (hitbox + move_over timing) from the moves in moves_<who>.gd.

    python tools/quickrig/frames.py            # every fighter in roster.gd
    python tools/quickrig/frames.py jeff       # just Jeff
    python tools/quickrig/frames.py --check    # validate + report stale files, write nothing

Move timing lives in each move dict in scripts/fight/moves_<who>.gd:
    clip's last key         full pose clip length (frames at 60/s)
    "end": N                when the move releases him, if not the clip's last key (optional)
    "hb": [[on, off], ...]  one [on, off) frame window per hit, same order as attacks/<who>/<move>*.tres
    "len": N                retime the whole move uniformly to N frames (poses, end, hb, events)
Change those (e.g. stretch a clip / move "end" / slide "hb" / set "len"), then run this to regenerate
the frames file. See docs/FIGHT_MOVES.md.
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from make_fighter import find_godot  # noqa: E402


def build(game, names=(), check=False, godot=None, verbose=True):
    """Regenerate frames_<who>.tres for `names` (empty = everyone in roster.gd).
    Returns the Godot process exit code (0 ok, 1 errors or --check stale)."""
    game = os.path.abspath(game)
    if not os.path.isfile(os.path.join(game, "scripts", "fight", "roster.gd")):
        raise RuntimeError("frames: no scripts/fight/roster.gd in %s" % game)
    godot = godot or find_godot(None)
    if not godot:
        raise RuntimeError("frames: Godot not found (pass --godot or set GODOT)")
    tmp = os.path.join(game, "_frames_build.gd")
    shutil.copyfile(os.path.join(HERE, "frames_build.gd"), tmp)
    cmd = [godot, "--headless", "--path", game, "-s", "res://_frames_build.gd", "--"] + list(names)
    if check:
        cmd.append("--check")
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if verbose:
            for line in p.stdout.splitlines():
                if line.startswith("frames:") or "SCRIPT ERROR" in line or "Parse Error" in line:
                    print(line)
            if p.stderr.strip():
                for line in p.stderr.splitlines():
                    if "ERROR" in line or "Parse Error" in line or "SCRIPT" in line:
                        print(line)
            if p.returncode not in (0, 1) or not any(l.startswith("frames:") for l in p.stdout.splitlines()):
                print(p.stdout[-3000:])
                print(p.stderr[-3000:])
        return p.returncode
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("who", nargs="*", help="fighter keys (default: everyone in roster.gd)")
    ap.add_argument("--check", action="store_true", help="validate moves and report stale frames files without writing")
    ap.add_argument("--game", default=os.path.join(REPO, "godot", "hula"), help="Godot fight project folder")
    ap.add_argument("--godot", default=None, help="Godot executable (else $GODOT / sandbox lookup)")
    a = ap.parse_args()
    try:
        return build(a.game, a.who, check=a.check, godot=a.godot)
    except RuntimeError as e:
        print(str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())

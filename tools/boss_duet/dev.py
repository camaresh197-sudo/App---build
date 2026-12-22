#!/usr/bin/env python3
"""One tool for the boss-animation dev loop (for the AI developer, not for players).

  python3 tools/boss_duet/dev.py clips duo_pat_pj,duo_line        # clip check, <=3 moves in parallel, table
  python3 tools/boss_duet/dev.py variants SPEC.json [--apply NAME | --apply-best] [--no-base]
  python3 tools/boss_duet/dev.py sheet duo_pat_pj [--frames 10,20,30]   # prints the contact-sheet PNG path
  python3 tools/boss_duet/dev.py full [--shards 3] [--no-install]  # build + GLB post-pipeline + install + verify (no git)
  python3 tools/boss_duet/dev.py verify [DIR]                      # GLB animation names / sizes / boss.gd check only
  python3 tools/boss_duet/dev.py game --start 20 --end 30 [OUT.mp4] [-- extra render_boss.py args]

clips     One blender process per move (max --jobs, default 3), `build_duet.py --only MOVE --cache-dir CACHE`.
          Prints: move, clipping frames, the 2 worst CLIP lines. A duo_* move also runs duo_groove first (its planted foot
          pins feed every later move, same as build_parallel.py); --no-groove skips that (faster, slightly different poses).
variants  SPEC = {"moves": "duo_x" (or "a,b"), "variants": {"name": [["old text", "new text"], ...]}}.
          Each variant = a patched COPY of build_duet.py in WORK/variants/NAME (every old text must occur exactly once in
          build_duet.py or the run aborts before building). A "base" run of the unpatched file is added for comparison
          (--no-base drops it). Prints clip frames per move per variant and the best. --apply NAME writes that variant's
          replacements into the repo build_duet.py (no build); --apply-best does so after the run (only if strictly better
          than base). The repo file is never touched otherwise.
sheet     Contact sheet (build_duet.py --render [--frames]) of one move; prints the path.
full      build_parallel.py (3 shards) -> prune_glb_morphs -> Jeff hair prep -> blender decimate 0.60 -> splice -> verify ->
          backup + copy to godot/hula/art/{jeff_boss,patrick}.glb and data json (who='JP' for disco_point, floss, grapevine_l,
          grapevine_r, run_man; duo_cuddle key dropped) -> godot --headless --check-only boss.gd. Stops before any git step.
          Nothing is installed if the verification of the new files fails. Long (tens of minutes).
game      Thin wrapper over tools/render_boss.py (needs godot, ffmpeg, xvfb-run).

Env: BOSS_JEFF_BLEND, BOSS_PAT_BLEND (inputs), BLENDER, GODOT (binaries), BOSS_DEV_WORK (work dir, default
<scratchpad or tmp>/boss_dev; the contact-check cache lives in WORK/cache and is shared by all subcommands).
Rules baked in: --art is never passed together with --only (a partial GLB would lack the other moves); only `full` writes
into godot/hula; nothing here commits or pushes.
"""
import sys, os, re, json, time, shutil, struct, argparse, subprocess, tempfile, glob

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(HERE, "build_duet.py")
ART = os.path.join(REPO, "godot", "hula", "art")
DATA = os.path.join(REPO, "godot", "hula", "data", "data_boss_moves.json")
SCRATCH = "/tmp/claude-0/s/737407623511/scratchpad"
JEFF = os.environ.get("BOSS_JEFF_BLEND", os.path.join(SCRATCH, "bj3", "jeff_boss.blend"))
PAT = os.environ.get("BOSS_PAT_BLEND", os.path.join(SCRATCH, "bp2", "patrick.blend"))
BLENDER = os.environ.get("BLENDER", "blender")
GODOT = os.environ.get("GODOT", "godot")
WORK = os.path.abspath(os.environ.get("BOSS_DEV_WORK", os.path.join(SCRATCH if os.path.isdir(SCRATCH) else tempfile.gettempdir(), "boss_dev")))
CACHE = os.path.join(WORK, "cache")
GROOVE = "duo_groove"
JP_FIX = ["disco_point", "floss", "grapevine_l", "grapevine_r", "run_man"]
DROP_KEYS = ["duo_cuddle"]
HAIR_RATIO = "0.60"   # user override: spend crowd face savings on Jeff; denser hair (25.9k -> ~104k tris, +78k, under the ~192k crowd saving)
T0 = time.time()


def log(msg):
    print("[%s +%4ds] %s" % (time.strftime("%H:%M:%S"), time.time() - T0, msg), flush=True)


def die(msg, code=1):
    print("[%s] ERROR: %s" % (time.strftime("%H:%M:%S"), msg), file=sys.stderr, flush=True)
    sys.exit(code)


def need_bin(b):
    p = shutil.which(b)
    if not p: die("binary not found on PATH: %s (set BLENDER / GODOT)" % b)
    return p


def need_inputs():
    for label, p, env in (("Jeff", JEFF, "BOSS_JEFF_BLEND"), ("Patrick", PAT, "BOSS_PAT_BLEND")):
        if not os.path.isfile(p): die("%s blend not found: %s (set %s)" % (label, p, env))
    need_bin(BLENDER)


def known_moves(src_text=None):
    src = src_text if src_text is not None else open(SRC).read()
    order = []
    for n in re.findall(r'want\("([A-Za-z0-9_]+)"\)', src) + re.findall(r'\("(grapevine_[rl])", (?:True|False)\)', src):
        if n not in order: order.append(n)
    return order


def parse_moves(arg, known):
    moves = [m for m in re.split(r"[,\s]+", arg) if m]
    if not moves: die("no moves given")
    bad = [m for m in moves if m not in known]
    if bad: die("unknown move(s) %s; known: %s" % (bad, ", ".join(known)))
    return moves


def only_list(moves, groove=True):
    only = list(moves)
    if groove and GROOVE not in only and any(m.startswith("duo_") for m in only): only.insert(0, GROOVE)
    return only


def build_cmd(script, out, only, extra=()):
    # never --art here: a partial GLB export would lack every move that is not in --only
    assert "--art" not in extra
    return [BLENDER, "-b", "-P", script, "--", "--jeff", JEFF, "--patrick", PAT, "--out", out,
            "--only", ",".join(only), "--cache-dir", CACHE] + list(extra)


def run_pool(jobs, maxpar):
    """jobs: list of (key, cmd, logpath). Runs up to maxpar at once. Returns {key: returncode}."""
    pending, running, rc = list(jobs), {}, {}
    while pending or running:
        while pending and len(running) < maxpar:
            key, cmd, lp = pending.pop(0)
            os.makedirs(os.path.dirname(lp), exist_ok=True)
            running[key] = (subprocess.Popen(cmd, stdout=open(lp, "w"), stderr=subprocess.STDOUT), time.time(), lp)
            log("started %s (log %s)" % (key, lp))
        time.sleep(1.0)
        for key in list(running):
            p, t, lp = running[key]
            if p.poll() is not None:
                rc[key] = p.returncode; del running[key]
                log("finished %s rc=%d after %.0fs" % (key, p.returncode, time.time() - t))
    return rc


def parse_log(path):
    """-> {move: [(frame, tris, parts), ...]} from 'ACTION JP name' / '   CLIP f.. n tris {..}' lines, plus summary dict."""
    clips, cur, summary = {}, None, {}
    for line in open(path, errors="replace"):
        m = re.match(r"ACTION JP (\S+)", line)
        if m: cur = m.group(1); clips[cur] = []; continue
        m = re.match(r"\s+CLIP f(\d+)\s+(\d+) tris (.*)", line)
        if m and cur: clips[cur].append((int(m.group(1)), int(m.group(2)), m.group(3).strip())); continue
        m = re.match(r"CLIP SUMMARY (\{.*\})", line)
        if m: summary = eval(m.group(1), {"__builtins__": {}})
    return clips, summary


def blender_error(lp):
    try: lines = open(lp, errors="replace").read().splitlines()
    except OSError: return "(no log)"
    tb = [i for i, l in enumerate(lines) if l.startswith("Traceback")]
    return "\n".join(lines[tb[-1]:][:25] if tb else lines[-15:])


def table(rows, header):
    w = [max(len(str(r[i])) for r in [header] + rows) for i in range(len(header))]
    out = ["  ".join(str(c).ljust(w[i]) for i, c in enumerate(header)), "  ".join("-" * x for x in w)]
    out += ["  ".join(str(c).ljust(w[i]) for i, c in enumerate(r)) for r in rows]
    print("\n".join(out), flush=True)


# ---------------------------------------------------------------- clips
def cmd_clips(a):
    need_inputs(); os.makedirs(CACHE, exist_ok=True)
    known = known_moves(); moves = parse_moves(a.moves, known)
    run = os.path.join(WORK, "clips_" + time.strftime("%H%M%S"))
    jobs = [(m, build_cmd(SRC, os.path.join(run, m), only_list([m], not a.no_groove), ["--fast-check"] if a.fast_check else []),
             os.path.join(run, m, "log.txt")) for m in moves]
    log("clips: %s (%d parallel, cache %s)" % (moves, min(a.jobs, len(moves)), CACHE))
    rc = run_pool(jobs, a.jobs); rows = []
    for m in moves:
        lp = os.path.join(run, m, "log.txt")
        if rc[m] != 0:
            rows.append((m, "FAILED", "rc=%d" % rc[m])); print("--- %s failed:\n%s" % (m, blender_error(lp))); continue
        clips, summ = parse_log(lp)
        n = summ.get(m, len(clips.get(m, [])))
        top = sorted(clips.get(m, []), key=lambda c: -c[1])[:2]
        rows.append((m, n, " | ".join("f%d %dtris %s" % c for c in top) or "-"))
    table(rows, ("move", "clip frames", "top 2 CLIP lines"))
    log("logs under %s" % run)
    return 1 if any(r[1] == "FAILED" for r in rows) else 0


# ---------------------------------------------------------------- variants
def apply_patch(text, reps, label):
    for i, (old, new) in enumerate(reps):
        c = text.count(old)
        if c != 1: die("%s: replacement #%d old text occurs %d times (need exactly 1): %r" % (label, i + 1, c, old[:80]))
        text = text.replace(old, new)
    return text


def cmd_variants(a):
    try: spec = json.load(open(a.spec))
    except (OSError, ValueError) as e: die("cannot read spec %s: %s" % (a.spec, e))
    if "moves" not in spec or not isinstance(spec.get("variants"), dict) or not spec["variants"]:
        die('spec must be {"moves": "duo_x", "variants": {"name": [["old","new"], ...]}}')
    base = open(SRC).read(); known = known_moves(base)
    moves = parse_moves(spec["moves"] if isinstance(spec["moves"], str) else ",".join(spec["moves"]), known)
    patched = {}
    for name, reps in spec["variants"].items():
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name == "base": die("bad variant name %r" % name)
        if not all(isinstance(r, list) and len(r) == 2 for r in reps): die("variant %s: replacements must be [old,new] pairs" % name)
        patched[name] = apply_patch(base, reps, "variant " + name)        # aborts before any build
    if a.apply:
        if a.apply not in patched: die("--apply: no variant %r (have %s)" % (a.apply, list(patched)))
        open(SRC, "w").write(apply_patch(base, spec["variants"][a.apply], a.apply))
        log("applied variant %s to %s (not committed)" % (a.apply, SRC)); return 0
    need_inputs(); os.makedirs(CACHE, exist_ok=True)
    run = os.path.join(WORK, "variants_" + time.strftime("%H%M%S"))
    if not a.no_base: patched = dict({"base": base}, **patched)
    jobs = []
    for name, text in patched.items():
        d = os.path.join(run, name); os.makedirs(d, exist_ok=True)
        script = os.path.join(d, "build_duet.py")
        open(script, "w").write(text)
        dstp = os.path.join(d, "plant.py")
        try: os.symlink(os.path.join(HERE, "plant.py"), dstp)     # build_duet imports it from its own dir
        except OSError:
            if os.path.exists(dstp): os.remove(dstp)               # stale symlink/file in the variant dir made copy2 raise SameFileError
            shutil.copy2(os.path.join(HERE, "plant.py"), dstp)    # Windows without symlink right
        jobs.append((name, build_cmd(script, os.path.join(d, "out"), only_list(moves, not a.no_groove)), os.path.join(d, "log.txt")))
    log("variants: %s on %s (%d parallel)" % (list(patched), moves, a.jobs))
    rc = run_pool(jobs, a.jobs); res = {}
    for name in patched:
        lp = os.path.join(run, name, "log.txt")
        if rc[name] != 0: print("--- variant %s failed:\n%s" % (name, blender_error(lp))); continue
        clips, summ = parse_log(lp)
        res[name] = {m: summ.get(m, len(clips.get(m, []))) for m in moves}
    rows = [(n, *[res[n][m] if n in res else "FAIL" for m in moves], sum(res[n].values()) if n in res else "FAIL") for n in patched]
    table(rows, ("variant", *moves, "total"))
    if not res: return 1
    best = min(res, key=lambda n: (sum(res[n].values()), n != "base"))
    print("best: %s (%d clip frames)%s" % (best, sum(res[best].values()),
          "" if "base" not in res else "; base %d" % sum(res["base"].values())), flush=True)
    if a.apply_best:
        if best == "base" or ("base" in res and sum(res[best].values()) >= sum(res["base"].values())):
            log("--apply-best: nothing beats base, repo file unchanged")
        else:
            open(SRC, "w").write(apply_patch(base, spec["variants"][best], best)); log("applied %s to %s" % (best, SRC))
    return 0


# ---------------------------------------------------------------- sheet
def cmd_sheet(a):
    need_inputs(); os.makedirs(CACHE, exist_ok=True)
    moves = parse_moves(a.move, known_moves()); out = os.path.join(WORK, "sheet_" + moves[0])
    extra = ["--render"] + (["--frames", a.frames] if a.frames else [])
    if a.frames and not re.fullmatch(r"\d+(,\d+)*", a.frames): die("--frames must look like 10,20,30")
    lp = os.path.join(out, "log.txt"); os.makedirs(out, exist_ok=True)
    for old in glob.glob(os.path.join(out, "sheet_*.png")): os.remove(old)
    log("rendering %s sheet" % moves[0])
    rc = run_pool([("sheet", build_cmd(SRC, out, only_list(moves, not a.no_groove), extra), lp)], 1)["sheet"]
    png = os.path.join(out, "sheet_%s.png" % moves[0])
    if rc != 0 or not os.path.exists(png): die("sheet failed rc=%d\n%s" % (rc, blender_error(lp)))
    print(png); return 0


# ---------------------------------------------------------------- GLB checks
def glb_json(path):
    with open(path, "rb") as f:
        magic, ver, _ = struct.unpack("<4sII", f.read(12))
        if magic != b"glTF" or ver != 2: raise ValueError("not a glTF 2 binary")
        jlen, _ = struct.unpack("<II", f.read(8))
        return json.loads(f.read(jlen))


def glb_anims(path): return sorted(x.get("name", "") for x in glb_json(path).get("animations", []))


def verify_set(art_dir, data_path, ref_art=None, check_godot=True):
    """True if the GLBs in art_dir + data json are consistent. Prints each check."""
    ok = True
    def chk(cond, msg):
        nonlocal ok
        print("  %s %s" % ("ok  " if cond else "FAIL", msg), flush=True); ok = ok and cond
    names = {}
    for g in ("jeff_boss.glb", "patrick.glb"):
        p = os.path.join(art_dir, g)
        if not os.path.isfile(p): chk(False, "missing %s" % p); continue
        try: names[g] = set(glb_anims(p))
        except Exception as e: chk(False, "%s unreadable: %s" % (g, e)); continue
        sz = os.path.getsize(p); line = "%s %.2f MB, %d animations" % (g, sz / 1048576.0, len(names[g]))
        if ref_art and os.path.isfile(os.path.join(ref_art, g)):
            line += " (installed: %.2f MB)" % (os.path.getsize(os.path.join(ref_art, g)) / 1048576.0)
            lost = set(glb_anims(os.path.join(ref_art, g))) - names[g] - set(DROP_KEYS)
            chk(not lost, "no animation lost vs installed %s%s" % (g, (": lost %s" % sorted(lost)) if lost else ""))
        chk(sz > 100000, line)
    try: data = json.load(open(data_path))
    except Exception as e: chk(False, "data json unreadable: %s" % e); data = {}
    for mv, v in data.items():
        if mv.startswith("_"): continue
        for who, g in (("J", "jeff_boss.glb"), ("P", "patrick.glb")):
            if (v["who"] == who or v["who"] == "JP") and g in names:
                chk(mv in names[g], "move %s (%s) animation present in %s" % (mv, v["who"], g)) if mv not in names[g] else None
    chk(all(k not in data for k in DROP_KEYS), "data json has no %s" % DROP_KEYS)
    chk(all(data.get(k, {}).get("who") == "JP" for k in JP_FIX if k in data), "who=JP for %s" % JP_FIX)
    print("  info moves in data json: %d (all animations present when no FAIL above)" % len([k for k in data if not k.startswith("_")]))
    if check_godot:
        g = shutil.which(GODOT)
        if not g: chk(False, "godot not found (set GODOT)")
        else:
            r = subprocess.run([g, "--headless", "--path", os.path.join(REPO, "godot", "hula"), "--check-only", "--script",
                                "res://scripts/boss.gd"], capture_output=True, text=True, timeout=300)
            chk(r.returncode == 0, "godot --headless --check-only boss.gd rc=%d%s" % (
                r.returncode, "" if r.returncode == 0 else "\n" + (r.stdout + r.stderr)[-1500:]))
    return ok


def cmd_verify(a):
    d = a.dir or ART
    data = os.path.join(d, "..", "moves.json") if a.dir and os.path.exists(os.path.join(d, "..", "moves.json")) else DATA
    return 0 if verify_set(d, data) else 1


# ---------------------------------------------------------------- full
def step(name, cmd, lp, **kw):
    t = time.time(); log("step: %s" % name)
    with open(lp, "w") as f: r = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, **kw)
    if r.returncode != 0:
        tail = "\n".join(open(lp, errors="replace").read().splitlines()[-20:])
        die("step '%s' failed rc=%d (log %s)\n%s" % (name, r.returncode, lp, tail))
    log("  done in %.0fs" % (time.time() - t))


def cmd_full(a):
    need_inputs(); need_bin(GODOT)
    if subprocess.run([sys.executable, "-c", "import numpy"], capture_output=True).returncode != 0: die("numpy missing (hair splice needs it)")
    out = os.path.join(WORK, "full_" + time.strftime("%Y%m%d_%H%M%S")); os.makedirs(out)
    raw, post = os.path.join(out, "build"), os.path.join(out, "post")
    os.makedirs(post)
    moves_json = os.path.join(out, "moves.json"); shutil.copy(DATA, moves_json)
    log("full build into %s" % out)
    # build_parallel runs --only shards (never --art on them) and the merge step exports to --art
    step("parallel build (%d shards) + merge" % a.shards,
         [sys.executable, os.path.join(HERE, "build_parallel.py"), "--jeff", JEFF, "--patrick", PAT, "--out", raw,
          "--art", os.path.join(raw, "art"), "--data", moves_json, "--shards", str(a.shards), "--blender", BLENDER],
         os.path.join(out, "build.log"))
    for g in ("jeff_boss.glb", "patrick.glb"):
        if not os.path.isfile(os.path.join(raw, "art", g)): die("build produced no %s (see %s/log.txt, merge_log.txt)" % (g, raw))
        shutil.copy(os.path.join(raw, "art", g), os.path.join(post, g))
    clips, summ = parse_log(os.path.join(raw, "log.txt")) if os.path.exists(os.path.join(raw, "log.txt")) else ({}, {})
    log("clip frames per move: %s" % {k: v for k, v in summ.items() if v})
    step("prune morphs", [sys.executable, os.path.join(HERE, "prune_glb_morphs.py")] + [os.path.join(post, g) for g in ("jeff_boss.glb", "patrick.glb")],
         os.path.join(out, "prune.log"))
    jeff = os.path.join(post, "jeff_boss.glb"); hair = os.path.join(post, "hair_only.glb"); pre = os.path.join(post, "hair_dec")
    step("hair prep", [sys.executable, os.path.join(HERE, "glb_hair_prep.py"), jeff, hair], os.path.join(out, "hair_prep.log"))
    step("hair decimate %s" % HAIR_RATIO, [BLENDER, "--background", "--factory-startup", "--python", os.path.join(HERE, "glb_hair_decimate.py"),
         "--", hair, pre, HAIR_RATIO], os.path.join(out, "hair_dec.log"))
    spliced = os.path.join(post, "jeff_spliced.glb")
    step("hair splice", [sys.executable, os.path.join(HERE, "glb_hair_splice.py"), jeff, pre, spliced], os.path.join(out, "hair_splice.log"))
    os.replace(spliced, jeff)
    pa = os.path.join(os.path.dirname(HERE), "pillar_anims", "append_anims.py")          # the pillar level's 8 solo clips live in jeff_boss.glb too
    if os.path.isfile(pa):
        step("pillar clips", [sys.executable, pa, "--src", jeff, "--out", jeff], os.path.join(out, "pillar_anims.log"))
    ib = os.path.join(HERE, "intro_blow.py")                                             # the intro blowjob (duo_blow, 10 s) in both glbs
    if os.path.isfile(ib):
        step("intro blow clip", [sys.executable, ib, "--bake", jeff, os.path.join(post, "patrick.glb")], os.path.join(out, "intro_blow.log"))
    gp = os.path.join(HERE, "grope_pj.py")                                               # duo_grope_pj re-solved on the current bodies
    if os.path.isfile(gp):
        step("grope clip", [sys.executable, gp, "--bake", jeff, os.path.join(post, "patrick.glb")], os.path.join(out, "grope_pj.log"))
    data = json.load(open(moves_json))
    for k in JP_FIX:
        if k in data: data[k]["who"] = "JP"
        else: log("note: %s not in data json" % k)
    for k in DROP_KEYS: data.pop(k, None)
    fixed = os.path.join(post, "data_boss_moves.json")
    json.dump(data, open(fixed, "w"), indent=1, sort_keys=True)
    log("verifying the new files before installing")
    if not verify_set(post, fixed, ref_art=ART, check_godot=False):
        die("verification failed; nothing installed. Files are in %s" % post)
    if a.no_install: log("--no-install: files left in %s" % post); return 0
    bk = os.path.join(out, "backup"); os.makedirs(bk)
    for src in (os.path.join(ART, "jeff_boss.glb"), os.path.join(ART, "patrick.glb"), DATA): shutil.copy(src, bk)
    shutil.copy(jeff, os.path.join(ART, "jeff_boss.glb")); shutil.copy(os.path.join(post, "patrick.glb"), os.path.join(ART, "patrick.glb"))
    shutil.copy(fixed, DATA)
    log("installed into godot/hula (old files saved in %s); verifying with godot" % bk)
    ok = verify_set(ART, DATA)
    log("full done: %s. Not committed, not pushed. Delete stale godot/hula/art/*.import if Godot complains." % ("OK" if ok else "VERIFY FAILED"))
    return 0 if ok else 1


# ---------------------------------------------------------------- game
def cmd_game(a):
    need_bin(GODOT)
    if a.end <= a.start: die("--end must be greater than --start")
    out = os.path.abspath(a.out or os.path.join(WORK, "game_%s_%s.mp4" % (a.start, a.end))); os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = [sys.executable, os.path.join(REPO, "tools", "render_boss.py"), out, "--start", str(a.start), "--end", str(a.end)] + a.extra
    log("game render: %s" % " ".join(cmd))
    rc = subprocess.call(cmd)
    if rc == 0: print(out)
    return rc


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("clips"); c.add_argument("moves"); c.add_argument("--jobs", type=int, default=3)
    c.add_argument("--no-groove", action="store_true"); c.add_argument("--fast-check", action="store_true"); c.set_defaults(f=cmd_clips)
    v = sp.add_parser("variants"); v.add_argument("spec"); v.add_argument("--jobs", type=int, default=3)
    v.add_argument("--apply"); v.add_argument("--apply-best", action="store_true"); v.add_argument("--no-base", action="store_true")
    v.add_argument("--no-groove", action="store_true"); v.set_defaults(f=cmd_variants)
    s = sp.add_parser("sheet"); s.add_argument("move"); s.add_argument("--frames"); s.add_argument("--no-groove", action="store_true"); s.set_defaults(f=cmd_sheet)
    f = sp.add_parser("full"); f.add_argument("--shards", type=int, default=3); f.add_argument("--no-install", action="store_true"); f.set_defaults(f=cmd_full)
    vf = sp.add_parser("verify"); vf.add_argument("dir", nargs="?"); vf.set_defaults(f=cmd_verify)
    g = sp.add_parser("game"); g.add_argument("--start", type=float, required=True); g.add_argument("--end", type=float, required=True)
    g.add_argument("out", nargs="?"); g.add_argument("extra", nargs=argparse.REMAINDER); g.set_defaults(f=cmd_game)
    a = ap.parse_args()
    if getattr(a, "extra", None) and a.extra[:1] == ["--"]: a.extra = a.extra[1:]
    if getattr(a, "jobs", 3) < 1: die("--jobs must be >= 1")
    sys.exit(a.f(a))


if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: die("interrupted", 130)

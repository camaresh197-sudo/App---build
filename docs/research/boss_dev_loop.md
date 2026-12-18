# Boss animation dev loop (`tools/boss_duet/dev.py`)

One tool for the AI developer. Full usage is in the docstring at the top of the file.

- `dev.py clips duo_a,duo_b`: clip frames and the 2 worst CLIP lines per move, one blender process per move (max 3), shared cache.
- `dev.py variants SPEC.json [--apply NAME | --apply-best]`: SPEC `{"moves":"duo_x","variants":{"name":[["old","new"]]}}`; each variant is a patched copy of `build_duet.py` (old text must occur exactly once); table of clip frames plus a `base` run; best variant; `--apply` writes it into the repo file.
- `dev.py sheet MOVE [--frames a,b]`: prints the contact-sheet PNG path.
- `dev.py full`: parallel build, prune, Jeff hair decimate 0.15 + splice, verify, backup, install into `godot/hula`, `godot --check-only boss.gd`. No git step. `--no-install` stops after verification.
- `dev.py verify [DIR]`, `dev.py game --start S --end E` (wraps `tools/render_boss.py`).

Env: `BOSS_JEFF_BLEND`, `BOSS_PAT_BLEND`, `BLENDER`, `GODOT`, `BOSS_DEV_WORK`.

Facts: a `duo_*` move also runs `duo_groove` first (its foot pins feed later moves, as in `build_parallel.py`), about 4 min cold for `duo_pat_pj`, less with the cache; `--no-groove` skips it. `--art` is never combined with `--only`. 
Measured (4 shared cores): `clips duo_pat_pj` 245 s; `variants` with base + 2 variants in parallel 397 s (0 clip frames each). `full` not run yet.

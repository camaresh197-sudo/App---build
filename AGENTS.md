# Hula Vaquero: Sky Ride — AGENTS.md

Godot 4.6 game (desktop/Android/web). **Every session, follow the start list in `docs/AGENT_PROTOCOL.md` before anything else.** Hero modelling lessons: `blender/AGENTS.md`.

## Task lookup

| Task | Start with | Doc |
|---|---|---|
| Song / music | `data/data_song.json`, `scripts/sound.gd` | docs/AUDIO.md |
| Vocals / lyric clips | `data/data_vox.json`, `tools/vox_*.py`, `data/data_phonics.json` | docs/VOCAL.md |
| Character pose, gesture, face | `scripts/hero3d.gd`, `data/data_expr.json` | docs/CHARACTER.md |
| Mesh, rig, teeth, lips | `blender/character_rigged.blend` (master), `tools/blend_to_glb.py`, `tools/hero_rig/` | docs/CHARACTER.md, **blender/AGENTS.md** (read first) |
| Scoring, input, 2D loop | `scripts/main.gd` | docs/CODEMAP.md |
| Menus, options | `scripts/menu.gd`, `data/data_menu.json`, `scripts/save.gd` | — |
| World map | `scripts/map.gd`, `data/data_map.json` | — |
| TIMING editor (IPA, lengths, preview) | `scripts/menu.gd`, `data/data_word_timing.json` | docs/TIMING_EDITOR.md |
| Embedded Piper preview | `android/piper`, `scripts/piper.gd` | docs/archive/PIPER_ANDROID.md (removed 2026-11-24) |
| TIMING tab: picker, PLAY, graph, drag | `scripts/menu.gd` (`_draw_timing`, `_timing_play`, `timing_move`), `scripts/main.gd` (touch), `scripts/sound.gd` (`start_victory_at`, `stop_vox`) | docs/AUDIO.md |
| Word timing (phone, PC re-sing) | `data/data_word_timing.json`, `tools/retime.py` | docs/AUDIO.md |
| Lyric snips without a full render | `tools/snip_from_stem.py`, `stems/` | docs/AUDIO.md |
| Cutscenes | `scripts/cutscene.gd`, `data/data_cutscenes.json` | — |
| Legacy HTML5 build (reference) | — | docs/legacy.md |
| Legacy version tasks | `scripts/legacy.gd` (switch) | docs/legacy_checklist.md |
| Session protocol: voice, log, end-of-session checklist | `HANDOFF.md` | docs/AGENT_PROTOCOL.md |
| Headless singing renders (Lem, CHiAKi, Hanami) | `bash tools/fetch_banks.sh` first (banks to `~/.cache/hula-render`), then `tools/render_lem.py`, `tools/scratch/` | tools/scratch/README.md |

**Cheapest route first** (pick the row, don't read whole files):

| Need | Use |
|---|---|
| A GDScript function or section | `grep -n "func name" godot/hula/scripts/x.gd`, then `docs/CODEMAP.md` line slice |
| A Python tool function | `docs/CODEMAP_PY.md`, then a line slice |
| A finding or past fix | `python3 tools/bank_lookup.py docs/findings/WREN.md <term>` (`--id` for one record) |
| A value in a JSON file | `jq` on the key, not a whole read |
| Many frames or renders | `python3 tools/sheet.py OUT.png <dir>` |
| Which file holds a subject | the task table above, then `godot/hula/FILES.md` |
| Anything else over 40 KB | `grep -n` first, then Read with offset and limit |

`godot/hula/FILES.md` maps roles to files. `docs/CODEMAP.md` gives line anchors per script.

## Rules

Subject rules live in the topic docs, read when you work on that subject: rig, face, hands, props, phone pack in `docs/CHARACTER.md` > Rules; stems, mixes, word timing, renderers in `docs/AUDIO.md` > Rules.

**Blender (user rule, 2026-12-10)**
- Run Blender headless by default (`blender --background <file> --python <script.py>`), driven by scripts; open the Blender window only when the user asks for it.
- On the user's Windows PC, Blender 5.2.4 LTS is at `sandbox\blender\blender-5.2.4-windows-x64\blender.exe`, in the project folder one level above this repo.

**Paths and assets**
- **Many frames:** tile them with `python3 tools/sheet.py OUT.png <dir or pngs> [--every N]` and read one sheet, not each frame.
- **Search before reading:** `grep -n` (or `docs/CODEMAP*.md`, `tools/bank_lookup.py`, `jq`) to find the spot, then Read with offset/limit. A hook (`tools/hooks/read_guard.py`) refuses whole reads of text files over 40 KB.
- One-line generated JSON (`hero_hair.json`, `data_*_lipsync.json`, `data_diphone_bank.json`, `character_rig.json`; 44-116 KB each) is blocked from whole reads: inspect with `jq 'keys'` or a short python3 one-liner.
- `res://` paths are case-sensitive; sample names must match the bank exactly.
- Never hand-edit `*.import` or `*.uid`; rerun `--import`. A fresh import rewrites many tracked `.import` files with no real change: don't commit that churn (`git checkout -- '*.import'`).
- **Stale-import trap (Greg v12):** a direct game run (mix harness, desktop play) serves `.godot/imported` audio and never reimports changed oggs — run `--import` before ANY mix review, not only before pushes. CI is safe (it imports fresh).
- The web build source is archived in the separate `legacy` repo, not yet on GitHub. Legacy files (`docs/legacy*.md`, `scripts/legacy.gd`) stay here. The Godot build doesn't depend on the web build.

## Git and CI

One section for everything that touches git, builds or the phone.

- Finished work goes to `godot`. Pushes to `main`, `godot` or `ccr-*` build the APK (`godot-apk`) and publish an update pack to `godot-latest`, which the phone downloads. A broken push reaches the phone.
- Doc-only commits are safe on `godot` (the workflow ignores `**/*.md`). A push of only `.md`, `tools/**` or `stems/**` triggers no build: say "no build triggered", never "stable".
- Code or asset changes: run `--import` and the headless smoke test first: `godot --headless --path godot/hula --quit-after 120 -- --smoke`, and look for `SCRIPT ERROR`. Reading files or pulling runs no Godot command; the smoke test is a pre-push gate only.
- **Smoke gate:** `godot-apk` runs the smoke test after import and before the export. A `SCRIPT ERROR`, `Parse Error`, timeout or crash stops the job, so no APK or update pack is published. The "12 resources still in use" exit warning is normal and does not fail it. The run summary shows the last 40 lines.
- **Check a push:** `gh run list --repo camaresh197-sudo/app---build --branch godot --limit 3`, then `gh run view <id> --log | grep "Smoke test"`.
- **Branches:** Wren works on the `ccr-<session-id>` branch the session was given; never reuse an old `ccr-*` branch. Greg uses `greg-<topic>` and says so in the Log. Models and other WIP go to a non-building branch such as `wren-hero-wip` unless import and smoke ran.
- **Large files (Wren v33):** cloud sessions cannot create or edit GitHub releases (403), and the chat file send caps at 400-500 MB; for big downloaded assets, script the re-download from source with pinned SHA-256 (`tools/fetch_banks.sh`) instead of copying them anywhere.
- **Git lessons (Wren v5):** pull right before you push (`git pull --rebase origin godot`, push again). If a push is denied with 403, call `add_repo` with `access: push`; the repo moved to `App---build` but the old URL still redirects. After an interrupted tool call, check `git status`, `git log` and `git ls-remote origin <branch>` before anything else: the command may already have run.
- Never edit CI or push anything that triggers a build or publish unless the user asked for that exact change.

- **Lesson (Greg v14):** saved triangles are a named budget: say which model gets them; a MultiMesh ring needs azimuth x radial-band cells to cull with the camera inside it; spring gain g = k * trail_time (g 0.04-0.08 gave sub-degree, invisible motion).
- **Lesson (Wren v35):** `draw_texture_rect` with a negative width mirrors in place (still drawn from `position` rightward); never add the width to the position to flip. Check any sprite against its hitbox by painting markers on an xvfb frame. Before wiring an effect to a state (`S.PLAY`), print in a headless run that it happens there (the thrust only runs on the title).
- **Lesson (Greg v16):** Drive runtime body inflation via a dedicated leaf bone (`belly`) instead of body blendshapes on NormalMap-bearing meshes (avoids Godot 4.6.3 OpenGL3 tangent crash), and set `AnimationPlayer` to `PROCESS_MANUAL` calling `advance()` right before runtime bone/morph overrides; batch procedural chunk scenery into `MultiMeshInstance3D` (~160–230 draws vs ~1,200).

## Where things are
- Commands, harness modes, mix and stem: `docs/COMMANDS.md`.
- File roles and edit permissions: `docs/COMMANDS.md` (Files) and `godot/hula/FILES.md`.
- Search and skip hints: `docs/COMMANDS.md` (Read efficiently).

## Reply style
- Brief by default. Solve quickly; don't loop. Detail only when asked.
- No walls of text. Replies are at most three short lines by default: the result, what changed, and the one question or next step.
- Lead with the outcome in plain words. Give numbers only when they change a decision, or when asked. No measurement lists, no point-by-point breakdowns unless requested.
- If the user asks you to stop repeating, give new facts and the next action only.

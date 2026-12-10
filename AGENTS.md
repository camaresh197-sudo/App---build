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

`godot/hula/FILES.md` maps roles to files. `docs/CODEMAP.md` gives line anchors per script.

## Rules

**Paths and assets**
- `res://` paths are case-sensitive; sample names must match the bank exactly.
- Never hand-edit `*.import` or `*.uid`; rerun `--import`. A fresh import rewrites many tracked `.import` files with no real change: don't commit that churn (`git checkout -- '*.import'`).
- **Stale-import trap (Greg v12):** a direct game run (mix harness, desktop play) serves `.godot/imported` audio and never reimports changed oggs — run `--import` before ANY mix review, not only before pushes. CI is safe (it imports fresh).
- The web build source is archived in the separate `legacy` repo, not yet on GitHub. Legacy files (`docs/legacy*.md`, `scripts/legacy.gd`) stay here. The Godot build doesn't depend on the web build.

**Renderer processes (Wren v32):** a forked multiprocessing worker hung in libgomp once torch or onnxruntime had run in the parent; use the `spawn` context with a per-worker thread limit.

**Character rig**
- **Code face shading (Wren v26):** a height-field feature needs a crisp ridge profile; a flat, round top has no single highlight line, the lit band wanders with light and yaw and the nose reads bent. Widen the base, not the top; for "looks X", compare shading before geometry.
- **Code props (Wren v28):** the rig pass sets `layers = 0` on every procedural mesh (the GLB is the only geometry), so a new prop under a bone draws nothing; set `layers = 1` after that pass, as `_thrust_prop` does.
- `character_rig.json` is the baseline the glb rig is matched against. If you change a control joint's position or scale formula in `hero3d.gd` (`_apply_face`, `pose`), regenerate it with `rigref`. Details: docs/CHARACTER.md.
- `tools/blend_to_glb.py` must keep `export_texcoords=True`, or the face albedo mis-maps.
- `face_*.py` passes are one-off: running one twice compounds it. Back up the master first.
- **Posed drivers beat creation args (Greg v13):** with the GLB rig active, the mouth tubes and nostril/nostril-adjacent pieces are file meshes skinned to bead bones (`_mouth_meshes` returns early when `rig_skel` exists), and `pose()` rewrites `fr.*` positions and scales every frame - placement and scale set at creation time are overridden. Tune the per-frame lines, not the `put()` arguments. The code head skin itself is procedural and always visible: `_face_pt` terms render above the file skin (verified by 8x hash A/B).

**Audio stems and word timing**
- `stems/` holds the victory instrument stem and vocal buses (~6.6 MB). Instruments never change, so snip from it. Re-extract only after an instrument, drum or ducking change, and only from one `mix` run: each real-time run has its own timeline.
- `positions.json` in `stems/` is a local, uncommitted cache; it rebuilds when a clip or stem changes.
- The game stores word timing but cannot re-sing. Audio changes need `tools/retime.py` on the PC, then a game update.
- Listening copies for the user come from `python3 tools/gd/gd.py listen <track> <secs> <out.ogg>` (movie mode, frame-locked). A real-time `mix` wav drifts headless (16ths at 111-158 ms, not 125) and sounds like stuttering; use it for levels only (W190).
- `gd.py listen` OUT must end in `.ogg`: a `.wav` name writes Vorbis inside a WAV container that nothing decodes. The victory song loops at 86.6 s; cut there. `--novox` gives the backing only (W226).
- The m9 victory lines (A0, A2, E2, E3, E3fin, D0, D4, D6) are SoulX-Singer, not Piper: never re-run `tools/piper_sing.py` on them, it would overwrite them. Re-render with `tools/scratch/soulx/` on the 0.42 s word grid, one note per word (W227, W228).
- A sung line missing from a run is a dropout. `snip_from_stem.py` warns and estimates it; check warnings before trusting a mix.
- **Mix harness in the cloud sandbox (Wren v28):** run it `--headless`. Under xvfb the 3D menu renders at ~225 ms a frame, Godot caps each process step at 0.133 s, and the sequencer runs at 0.59x while the capture runs in real time. Time the sound clock against wall time before judging any render.
- Headless DiffSinger (Lem ONNX bank, scratch renderer, Wren v31): sampling is random, so judge a render only over 5+ runs with the hit count. Group phones at vowel onsets (the consonants before a vowel belong to the previous note), use `en/ax` for unstressed schwa, and give each model its own speaker embedding.
- Word onsets exist only for B0–B2 in `data/data_word_timing.json`. The other 13 sung lines (`SUNG` in `tools/snip_from_stem.py`) have lyrics but no onsets.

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
- **Lesson (Wren v38):** `hero3d.gd` names suit parts by parent and child count (`spine_<n>`), and the suit file's `spine_2..8` are matched to those names. A `put(spine, ...)` created before the belt and buttons shifts every name, so the belt disappears without an error (W255). Add new meshes after the belt. Compatibility renders only the first 16 blend shapes of a mesh, so split a character's extra keys into a second mesh (W253-W254).
- **Lesson (Wren v35):** `draw_texture_rect` with a negative width mirrors in place (still drawn from `position` rightward); never add the width to the position to flip. Check any sprite against its hitbox by painting markers on an xvfb frame. Before wiring an effect to a state (`S.PLAY`), print in a headless run that it happens there (the thrust only runs on the title).
- **Lesson (Wren v27, updated v30):** a gesture runs on `gest_t`, not the time argument. `gd views GESTURE BEAT` and `shotter hands GESTURE BEAT` now set it (the number is the move's beat); before v30 `views` ignored it, so two "different" frames were one. Run scratch shotter modes under `timeout 60` and grep `SCRIPT ERROR` (a parse error never quits, so `gd run` sits to its 600 s timeout).
- **Hands on the body (Wren v30):** solve, don't type. `shotter hipgrip <move> <beat> <l|r>` skins the suit in that frame and searches the arm for a palm-on-hip grip (`eval live` measures the game's own pose). The posed suit is not symmetric, so solve each side; the results are the `GRIP_*` tables in `hero3d.gd`. A grip on something bigger than the hand is a squeeze: palm off (`HG_PALM_OFF`), fingertips and thumb on the cloth. Contact penalties are in metres, so weight them ~2e5; solve arm and thumb together. The hands draw from code (`HANDS_FROM_CODE`): change their shape in `hero3d.gd`, not in Blender (Wren v30).
- **Phone = exported pack (Wren v23):** exports pack only the imported `.scn` of a `.glb`, never the raw file; load it with `ResourceLoader`. Before saying the phone shows a change, render from the pack: `godot --headless --export-pack Android x.pck`, then `godot --main-pack x.pck -- <shotter args>`. After a CI change, read the run result before saying done.
- **Mix checks (Greg v11):** the real-time `mix` harness renders from the imported bank and the current `data_victory.json`; re-run `--import` after any clip re-render, and after each mix log the vocal onset positions (or a one-line debug print of `_vox_key`) before judging what you hear. A capture can drop out (-12 dB) and a JSON string bar plays no vox at all.

## Where things are
- Commands, harness modes, mix and stem: `docs/COMMANDS.md`.
- File roles and edit permissions: `docs/COMMANDS.md` (Files) and `godot/hula/FILES.md`.
- Search and skip hints: `docs/COMMANDS.md` (Read efficiently).

## Reply style
- Brief by default. Solve quickly; don't loop. Detail only when asked.
- No walls of text. Replies are at most three short lines by default: the result, what changed, and the one question or next step.
- Lead with the outcome in plain words. Give numbers only when they change a decision, or when asked. No measurement lists, no point-by-point breakdowns unless requested.
- If the user asks you to stop repeating, give new facts and the next action only.

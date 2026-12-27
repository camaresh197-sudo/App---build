# Git, CI, builds and pushes

Moved from `AGENTS.md` 2026-12-27 to keep per-turn context small. Read before any push or code edit.

- Finished work goes to `godot`. Pushes to `main`, `godot` or `ccr-*` build the APK (`godot-apk`) and publish an update pack to `godot-latest`, which the phone downloads. A broken push reaches the phone.
- Doc-only commits are safe on `godot` (the workflow ignores `**/*.md`). A push of only `.md`, `tools/**` or `stems/**` triggers no build: say "no build triggered", never "stable".
- Code or asset changes: run `--import` and the headless smoke test first: `godot --headless --path godot/hula --quit-after 120 -- --smoke`, and look for `SCRIPT ERROR`. Reading files or pulling runs no Godot command; the smoke test is a pre-push gate only.
- **Smoke gate:** `godot-apk` runs the smoke test after import and before the export. A `SCRIPT ERROR`, `Parse Error`, timeout or crash stops the job, so no APK or update pack is published. The "12 resources still in use" exit warning is normal and does not fail it. The run summary shows the last 40 lines.
- **Check a push:** `gh run list --repo camaresh197-sudo/app---build --branch godot --limit 3`, then `gh run view <id> --log | grep "Smoke test"`.
- **Branches:** Wren works on the `ccr-<session-id>` branch the session was given; never reuse an old `ccr-*` branch. Greg uses `greg-<topic>` and says so in the Log. Models and other WIP go to a non-building branch such as `wren-hero-wip` unless import and smoke ran.
- **Large files (Wren v33):** cloud sessions cannot create or edit GitHub releases (403), and the chat file send caps at 400-500 MB; for big downloaded assets, script the re-download from source with pinned SHA-256 (`tools/fetch_banks.sh`) instead of copying them anywhere.
- **Git lessons (Wren v5):** pull right before you push (`git pull --rebase origin godot`, push again). If a push is denied with 403, call `add_repo` with `access: push`; the repo moved to `App---build` but the old URL still redirects. After an interrupted tool call, check `git status`, `git log` and `git ls-remote origin <branch>` before anything else: the command may already have run.
- Never edit CI or push anything that triggers a build or publish unless the user asked for that exact change.
- **Import hygiene:** never hand-edit `*.import` or `*.uid`; rerun `--import`. A fresh import rewrites many tracked `.import` files with no real change: don't commit that churn (`git checkout -- '*.import'`).

## Lessons

- **Lesson (Greg v14):** saved triangles are a named budget: say which model gets them; a MultiMesh ring needs azimuth x radial-band cells to cull with the camera inside it; spring gain g = k * trail_time (g 0.04-0.08 gave sub-degree, invisible motion).
- **Lesson (Wren v35):** `draw_texture_rect` with a negative width mirrors in place (still drawn from `position` rightward); never add the width to the position to flip. Check any sprite against its hitbox by painting markers on an xvfb frame. Before wiring an effect to a state (`S.PLAY`), print in a headless run that it happens there (the thrust only runs on the title).

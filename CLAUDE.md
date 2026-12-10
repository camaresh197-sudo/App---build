# CLAUDE.md

**Every session, follow the start list in `docs/AGENT_PROTOCOL.md` before acting.**

## Hard rules (the ones that keep getting skipped)
1. **Findings bank:** the moment you learn something major, append one record to your own bank (Wren `docs/findings/WREN.md`, Greg `docs/FINDINGS.md`) BEFORE your next reply. Do not wait for the end.
2. **No claims.** At session end, note in the `HANDOFF.md` Log what you worked on.
3. **End of session:** when the user ends it or asks for the handoff, run `python3 tools/session_check.py` and do every item in `docs/END_OF_SESSION.md`. Tick each step in the reply; name any skipped one.
4. **Never push without the user's go-ahead.** Exception (user, 2026-12-10): commits whose every path is in the godot-apk paths-ignore list push at once (see AGENT_PROTOCOL.md > User overrides). `.md`-only pushes to `godot` build nothing; say "no build triggered".
5. No Stop hook blocks "done" (removed 2026-11-30 at the user's request). Run the checker by hand: `python3 tools/session_check.py` (Greg: `--agent greg`).

## Git
Push finished work to `godot`, not feature branches or `main`:
1. Work on a feature branch if needed
2. Commit with a detailed message
3. `git push origin <branch>:godot`

GitHub Actions and deploys watch `godot`.

## Project
Structure, file locations and task lookup: `AGENTS.md`.

## Audio
Victory vocals, lyrics, clips and the re-import step: `docs/AUDIO.md` > Victory vocals.

## Compact instructions
Keep the summary short. Keep only: the current task and branch; unpushed commits, uncommitted files and pending run ids; every user override from this session in exact wording; decisions the user made this session; the next step. Drop tool output, file contents, finished work already committed, and anything already in RESUME.md, START.md or the rule files (they are re-read from disk). After compacting, re-read RESUME.md and START.md before the next action.

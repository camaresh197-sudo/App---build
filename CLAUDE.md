# CLAUDE.md

**Every session, follow the start list in `docs/AGENT_PROTOCOL.md` before acting.**

## Hard rules (the ones that keep getting skipped)
1. **Findings bank:** the moment you learn something major, append one record to your own bank (Wren `docs/findings/WREN.md`, Greg `docs/FINDINGS.md`) BEFORE your next reply. Do not wait for the end. Also keep a tiny `docs/STATE_<task>.md` in the worktree (confirmed / ruled out / next step); read it and the bank BEFORE investigating and update it as facts land — never re-derive what is already written.
2. **No claims.** At session end, note in the `HANDOFF.md` Log what you worked on.
3. **End of session:** when the user ends it or asks for the handoff, run `python3 tools/session_check.py` by hand (Greg: `--agent greg`) and do every item in `docs/END_OF_SESSION.md`. Tick each step in the reply; name any skipped one.
4. **Push finished work to `godot`** (`git push origin <branch>:godot`; CI and deploys watch it), never `main` or feature branches, and **never without the user's go-ahead.** Exception (user, 2026-12-10): commits whose every path is in the godot-apk paths-ignore list push at once (AGENT_PROTOCOL.md > User overrides); say "no build triggered".

5. **Short replies.** The user wants brief answers: a few lines, no recaps, no unrequested status lists.
6. **Don't idle during renders/builds** (user, 2026-12-14): do any work that doesn't need the result while they run.

## Compact instructions
Keep only what no file or commit holds yet: the current task and its next step, and any user instruction or decision not yet written to a file (exact wording). Drop the rest; the SessionStart hook reloads START.md, git state and recent commits.

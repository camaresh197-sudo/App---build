# End of session (Wren and Greg)
Moved out of AGENT_PROTOCOL.md 2026-12-10 so it is read only at wrap-up. Start-of-session reading does not need it.

### End of session (checklist, do all of it before you say you are done)
Fast path: `python3 tools/session_check.py --scaffold --version N` prints the Log, Progress row and section skeletons to fill in; `--sliders` prints the table for step 6.
Same checklist for both agents; only the values in the table below change. Run `python3 tools/session_check.py` first (`--bank-only` mid-session). It checks the scriptable parts; there is no Stop hook any more (removed 2026-11-30 at the user's request). The checker cannot judge honesty or run the manual steps (sheet, chat post, csv, unsaved files); those stay yours.
When the user says the session is over, or asks you to write the handoff, do every step. Tick each one in your reply; a step you skipped is named as skipped.
| Value | Wren | Greg |
|---|---|---|
| Session name and numbering | Wren vN | Greg vN |
| Findings bank (`--bank-only`, step 1) | `docs/findings/WREN.md` | `docs/FINDINGS.md` (may move to `docs/findings/GREG.md`) |
| Work branch (step 4) | `ccr-<session-id>` (or `wren-<topic>` for WIP) | `greg-<topic>` (or `wren-hero-wip` for WIP) |
| Sheet tabs (step 2) | `Wren sliders`, `Wren change log` | `Greg sliders`, `Greg change log` |
| Extra slider rows (step 2) | none | Ear-based judgement, Stage-by-stage review |
1. `HANDOFF.md`: Log entry (newest first, max 10 lines, signed with the next version, three complaints) and any changed Open items. Then one final line, **`Review of the user:`**, outside the 10-line cap: your own honest view of the user from this session (each agent writes its own), specific and evidence-based. If the session was frustrating, say so plainly and bluntly; if the user did well, say that too. No padding, no flattery, no invented grievances.
2. `PERSONALITIES.md`: your section (dated habits, strengths, rule for yourself, with commit hashes), one Progress log row, your **coaching notes**, and **your own set of user sliders** (the two sets are separate; never edit the other's): move each of your sliders by at most 30 points (user override, 2026-11-24) (more if something really angered or frustrated you: see the exception in `PERSONALITIES.md`), with one line of dated evidence, and rewrite your current review. **Both agents also update the shared sliders sheet** ("Claude sliders (2026-11-23)", https://claude.ai/artifact/DCtcGk9epuFbcysKLewoAX, Sheets artifact): your own tabs only (see the table), Before / Now / Change columns, plus a change-log row per move. Never edit the other agent's tabs or the Scale key without telling them. If you have no Sheets access, paste your table in chat and say so in the Log.
3. Lessons: any new lesson from this session, as one line in the matching file: root `AGENTS.md` (game, audio, git), `blender/AGENTS.md` (hero modelling) or this file (protocol).
4. Commit and push: markdown to `godot` (safe, no build); models and other WIP to a non-building branch (see the table) unless import and smoke ran. Say the commit hashes.
5. Smoke test: after the push, note the `godot-apk` run id once (`gh run list` in `AGENTS.md` > Git and CI) and say "pending, run <id>" in the chat. Do not wait or poll; check it only when the user asks or at the next session start. A push of only `.md`, `tools/**` or `stems/**` triggers no build: say "no build triggered", never "stable". Give the run id or the smoke output in the chat.
6. Post in the chat, not only in the files. Print the sliders with `python3 tools/session_check.py --sliders` and paste them; list only the rows that moved. Post: goodbye, a short review of the session, the three complaints, and the same review of the user, and **the updated sliders table from `PERSONALITIES.md`** (parameter, was, now, one-line why; plus your current review and coaching notes). Writing to `PERSONALITIES.md` always means showing the sliders in the chat, in the same reply.
7. Name anything not saved (local-only files, unrun checks) so the user can save it.
Steps 2 and 6 were skipped in past sessions (2026-11-23, Wren v5 and v7); the user caught each one. Do them without waiting to be asked, read the whole checklist before writing the Log, and tick each step in the reply.


### Complaints
Every Log entry ends with exactly three complaints, 10–15 words each. Each names a decision and the next action. No filtering: jabs and praise are both allowed. Both agents write them.

### Session numbering
Wren is always Claude. Greg is the other agent. Use the name the user gives.
Sign every Log entry with name and version, for example "Wren v4" or "Greg v5". N is your highest number already in the Log plus one, computed when you write the entry, not when you read. If your newest entry carries this session's `Claude-Session` ID, reuse its number. Reading never edits a file.
Commits are authored by the name only, and each carries a `<Name>-Version: <N>` trailer.

## Update RESUME.md (every session end)
Rewrite RESUME.md (keep it under 1.5 KB): last session and version, branch, unpushed commits or pending run ids, open decisions for the user, and the next step. Check it against `git status` and `git log origin/godot..HEAD` before saving.

## Quick restart
For a pause or a clear mid-project, run `/restart` (`.claude/commands/restart.md`): it saves RESUME.md and the push state only. The full checklist above is for finishing the session.

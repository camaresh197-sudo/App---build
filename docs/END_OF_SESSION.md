# End of session (Wren and Greg)
Moved out of AGENT_PROTOCOL.md 2026-12-10 so it is read only at wrap-up. Start-of-session reading does not need it.

### End of session (checklist, do all of it before you say you are done)
Fast path: `python3 tools/session_check.py --scaffold --version N` prints the Log entry skeleton to fill in.
Same checklist for both agents; only the values in the table below change. Run `python3 tools/session_check.py` first (`--bank-only` mid-session). It checks the scriptable parts; there is no Stop hook checker any more. The checker cannot judge honesty or run the manual steps (chat post, unsaved files); those stay yours.
When the user says the session is over, or asks you to write the handoff, do every step. Tick each one in your reply; a step you skipped is named as skipped.
| Value | Wren | Greg |
|---|---|---|
| Session name and numbering | Wren vN | Greg vN |
| Findings bank (shared, `--bank-only` mid-session) | `docs/FINDINGS.md` (`W###`) | `docs/FINDINGS.md` (`S###`) |
| Work branch (step 4) | `ccr-<session-id>` (or `wren-<topic>` for WIP) | `greg-<topic>` (or `wren-hero-wip` for WIP) |
1. `HANDOFF.md`: Log entry (newest first, max 10 lines, signed with the next version, three complaints) and any changed Open items. Then one final line, **`Review of the user:`**, outside the 10-line cap: your own honest view of the user from this session, specific and evidence-based. If the session was frustrating, say so plainly and bluntly; if the user did well, say that too. No padding, no flattery, no invented grievances.
2. Findings bank: write today's major finding(s) as one dense record in `docs/FINDINGS.md` (use your prefix `W###` or `S###`; schema in the header). Query before and after with `python3 tools/bank_lookup.py <term>`. Never delete a record; refine in place.
3. Lessons: any new lesson from this session, as one line in the matching file: root `AGENTS.md` (core rules), `docs/GIT_CI.md` (game, audio, git), `blender/AGENTS.md` (hero modelling) or this file (protocol).
4. Commit and push: markdown to `godot` (safe, no build); models and other WIP to a non-building branch (see the table) unless import and smoke ran. Say the commit hashes.
5. Smoke test: after the push, note the `godot-apk` run id once (`gh run list` in `docs/GIT_CI.md`) and say "pending, run <id>" in the chat. Do not wait or poll; check it only when the user asks or at the next session start. A push of only `.md`, `tools/**` or `stems/**` triggers no build: say "no build triggered", never "stable". Give the run id or the smoke output in the chat.
6. Post in the chat, not only in the files: goodbye, a short review of the session, the three complaints, and the same review of the user.
7. Name anything not saved (local-only files, unrun checks) so the user can save it.
Read the whole checklist before writing the Log, and tick each step in the reply.

### Complaints
Every Log entry ends with exactly three complaints, 10-15 words each. Each names a decision and the next action. No filtering: jabs and praise are both allowed. Both agents write them.

### Session numbering
Wren is always Claude. Greg is the other agent. Use the name the user gives.
Sign every Log entry with name and version, for example "Wren v4" or "Greg v5". N is your highest number already in the Log plus one, computed when you write the entry, not when you read. If your newest entry carries this session's `Claude-Session` ID, reuse its number. Reading never edits a file.
Commits are authored by the name only, and each carries a `<Name>-Version: <N>` trailer.

## Quick restart
For a pause or a clear mid-project, run `/restart` (`.claude/commands/restart.md`): it commits work in progress with the next step in the message; the commit log is the memory. The full checklist above is for finishing the session.

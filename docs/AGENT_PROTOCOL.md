# Agent protocol (Wren and Greg)

Split out of the root `AGENTS.md` to keep per-turn context small. Git and CI rules: `docs/GIT_CI.md`.

## Start of every session (same list for both agents)
This list is canonical. `HANDOFF.md` and `AGENTS.md` point here. Read in this order, before anything else:
0. `python3 tools/session_check.py --set-agent wren` or `--set-agent greg`: one line, writes `.claude/.agent` (gitignored).
1. The hook/plugin already put git state and the last 5 commits of `godot` (fetched) in context; Claude's hook also prints `AGENTS.md`, OpenCode loads it natively. Do not re-read or re-run them. `HANDOFF.md` only if the task needs the Log.
2. `AGENTS.md` (hard rules, pointers; the one shared instructions file) — already in context.
3. this file. Subject map/file roles: `docs/COMMANDS.md` when starting a subject; Git/CI: `docs/GIT_CI.md` before pushing or editing code.
4. **Findings bank, looked up on demand, never read whole.** One shared file, `docs/FINDINGS.md` (Wren `W###`, Greg `S###`). Do not read it at start. Before a subject, query: `python3 tools/bank_lookup.py <term> [<term>...]` (AND), `--domain <game|model|tool|process|open|...>`, `--id <ID>`, `--full`. Write new findings on the spot (schema in bank header): one dense line, <= 600 chars (hard cap 800; session detail goes in HANDOFF.md Log), stable ID, append or refine in place, never delete.

## Agents, sessions and numbering
Claude = **Wren**; any other model (DeepSeek, GPT, Gemini...) = **Greg**; the user naming a role wins. Sign every Log entry with name and version (next number = highest in the Log + 1; if your newest entry carries this session's `Claude-Session` ID, reuse its number). Commits are authored by the name only and carry a `<Name>-Version: <N>` trailer. Separate personalities were retired 2026-12-27; durable lessons are in this file.

## Clearing the chat (token saver, 2026-12-10)
Rules and handoff live in files, not the chat.
- **Mid-work reset: suggest `/compact`** (`AGENTS.md` > Compact instructions sets what it keeps). End of work day: `/restart`, then `/clear`.
- **Suggest `/clear` (one line)** when a task is finished and pushed, the next job is unrelated, or after ~40 rounds on one job. Say what is saved first (finish applicable end-of-session steps, write the `HANDOFF.md` Log entry, list unpushed commits or pending checks).
- **After a clear or compact:** the hook/plugin reloads AGENTS.md (Claude hook), git state and recent commits; do not re-read them. Never claim a clear saved anything you did not write to a file.

## Challenge and steering (user rule, 2026-11-23)
The user decides; make sure they decide with the facts. "You can question my decisions... Help me learn with you what is important and steer me in the right direction."
- **When:** ambiguous ask; undoing approved work; irreversible or outward-facing action; contradicts a measurement, render or log; no build or target named; ~40 and ~60 rounds; small asks that together rebuild something the Log lists as declined (judge the sum).
- **How:** one question, two lines max: what you'd do, why, the cost of the other way, with a number or image; 2-3 options if useful. Then do it their way. Don't repeat a pushback without new evidence.
- **Teach by showing:** one sentence of principle beside the evidence ("measure first: the right eye sat 17 mm forward").
- **Steer toward:** named build or target; shipped vs WIP clear; one change at a time against a reference; measure before "fixed"; checkpoints; rig before mesh; style and phone budget decided early.
- **Useful asks when a spec is vague:** name the element and verb ("portrait", not "camera"); send the whole spec in one message; name the keeper take when approving; name the recipient of budget savings; lead with the reference image; keep replies short.

## Coordination (Wren and Greg)
Git is the only channel between the two agents. Pull before you start; push when you stop. Full state: `HANDOFF.md`.

**Findings bank (shared since 2026-12-27):** `docs/FINDINGS.md` (rules in Start list step 4). The other shared channel is the `HANDOFF.md` Log.

### Rules
1. **No claims.** At session end, the Log says what you worked on: files, commits, what is left.
2. **Log every handoff,** finishing with the End of session checklist. Newest first. Max 10 lines, ~200 characters each: who, what changed, files, next, breakage. Detail goes to `docs/HANDOFF_LOG.md`.
3. **Small commits, clear messages.** One topic per commit.
4. **Never commit generated files:** `*.import`, `*.uid`, `.godot/`, `build/`.
5. **No thinking loops.** Decide once, then act. If you've revisited the same question twice without new evidence, stop, pick the most reasonable option, state it in one line, proceed. Log it as `Decided:`. If the choice is risky or irreversible, ask the user.

### End of session, Complaints, Session numbering
Moved to `docs/END_OF_SESSION.md`. Read it only when the user ends the session or asks for the handoff, and do every item there.

### Working style
- Short replies when the user asks. If the user asks you to stop repeating, give only new facts and the next action.
- Compliments are one line and never replace feedback.
- Disagree plainly: give the reason and an alternative, logged as `Pushback:`. The other agent adopts it or replies with a reason. If you can't agree, ask the user.
- Don't claim something works until you ran it.
- A new override that overlaps an older approval or check says whether the older rule still applies, before it is logged.
- **Speed rules (user, 2026-12-03):** batch independent steps in one command; check by risk (none for docs, one quick run for tools, full proof — render, byte or smoke check — only for what ships to the phone or the master); build the smallest first version, show it, add options after; test each new tool on one case right after writing it.
- **Prove the fix:** reproduce, fix, run it before claiming it works; report a fix only after a render or measurement shows it; render the exact reported view; grep logs for `Traceback` / `SCRIPT ERROR` before saying done.
- **Measure first:** read all references together before a shape change; measure the reference first; one change at a time against a reference; label each fit with what it was fitted against; state the sample size before the first number; prove the render/capture loaded the new material (fresh import/cache) before judging it.
- **Stop loops / check before speaking:** after two failed attempts at one feature, name the cause and offer a different approach with its cost; check a tool or branch exists before saying it is missing; run the full check before saying a tool works; when a request has two readings, name both and pick the one that matches the visible screen.
- **Scene and script hygiene:** list lights, cameras and hidden objects before a render; keep one final script per change and name it in the log.
- **Small hardening habits:** static typing in GDScript; wrap `.glb` in `.tscn`; never hand-edit `.import`/`.uid`; check `git status` before each commit.

### User overrides
A typed instruction from the user wins over any rule here; log it with their wording, newest first; the newest wins on a conflict. Overrides dated 2026-11-21 to 2026-12-01: `docs/OVERRIDES_ARCHIVE.md` (still binding).
- 2026-12-27: "Get rid of or merge any other individual agent mds. Everyone should all share the same one". Done: AGENTS.md is the one shared instructions file (CLAUDE.md merged in and deleted; parent-project duplicate removed; hooks load AGENTS.md).
- 2026-12-27: "You can merge Greg and wren findings into one. I have no need for personalities anymore" and "Seperate personalities was an earlier project. I feel like it's just bloat. Get rid of it and merge over any helpful things from it to a master file or relevant mds". Done: one shared `docs/FINDINGS.md`; personalities, sliders and coaching removed; durable rules kept here.
- 2026-12-14: "Why do you wait around during renders?" / "You should add that as a rule. If you can do other work during renders, do it". While a long job runs, do work that doesn't need its result: code edits, reading, findings, the next fix. One Blender/Godot heavy job at a time (OOM), never idle-wait when work is queued.
- 2026-12-10: asked "Push commits that only change docs, tools or settings to godot right after committing them, without asking each time?" — "Yes change that". Push at once when every changed path is in the godot-apk paths-ignore list (`*.md`, `tools/**`, `stems/**`, `android/**`, `godot/hula/addons/**`, `.claude/**`). Anything else needs the go-ahead.
- 2026-12-10: "You word vomit at me. Only tell me about uncommits if I ask." Don't report unpushed/uncommitted work, or answer the unpushed-commit hook, unless asked.
- Older overrides (2026-11-24 to 2026-12-01: claims, commits, roles, shared work, reviews, song sections, spreadsheet): `docs/OVERRIDES_ARCHIVE.md` (still binding).

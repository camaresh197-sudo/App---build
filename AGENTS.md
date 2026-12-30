# Hula Vaquero: Sky Ride — AGENTS.md

Godot 4.6 game (desktop/Android/web). One shared instructions file for every agent (Claude, OpenCode, Codex, Greg). **Every session, follow the start list in `docs/AGENT_PROTOCOL.md` before anything else.**

## Hard rules (the ones that keep getting skipped)
1. **Findings bank:** append major findings to the shared `docs/FINDINGS.md` (Wren `W###`, Greg `S###`) BEFORE your next reply. Query with `python3 tools/bank_lookup.py <term>` (`--domain`, `--id`, `--brief`, `--limit N`, `--full`); old records live in `docs/archive/FINDINGS_archive.md` and are searched automatically. Never read the bank whole.
2. **No claims.** Session-end `HANDOFF.md` Log entries state only what files, commits or your own runs show.
3. **End of session:** run `python3 tools/session_check.py` (`--agent greg` for Greg) and do every item in `docs/END_OF_SESSION.md`; tick each step in the reply, name any skipped.
4. **Push finished work to `godot`** (`git push origin <branch>:godot`), never `main`/feature branches, and never without the user's go-ahead. Doc/tool-only paths-ignore pushes are the exception; **read `docs/GIT_CI.md` before any push or code edit**.
5. **Don't idle during renders/builds** (user, 2026-12-14): do work that doesn't need the result while they run.

## Compact instructions
Keep only what no file or commit holds yet: current task + next step, and unwritten user decisions (exact wording). Drop the rest; hooks/plugin reload git state and recent commits.

## Rules (full rules in topic docs, read when working on the subject)
- **Search before reading:** `grep -n` / `docs/CODEMAP*.md` / `bank_lookup.py` / `jq` first, then Read with offset/limit. Whole reads over 16 KB are refused; generated one-line JSON (`hero_hair.json`, `data_*_lipsync.json`, `data_diphone_bank.json`, `character_rig.json`) is blocked: use `jq 'keys'` or a short python3 one-liner. Tile many frames with `python3 tools/sheet.py OUT.png <dir>` and read one sheet.
- **Subject docs:** `docs/AUDIO.md` > Rules (stems, mixes, word timing, renderers); `docs/CHARACTER.md` > Rules (rig, face, hands, props, phone pack); `blender/AGENTS.md` (hero modelling, read first for mesh/rig/teeth/lips).
- **Blender (user rule, 2026-12-10):** headless by default (`blender --background <file> --python <script.py>`), driven by scripts; open the window only when asked. Windows binary: `sandbox\blender\blender-5.2.4-windows-x64\blender.exe` (project folder above this repo).
- **Assets:** `res://` is case-sensitive; sample names must match the bank. Never hand-edit `*.import`/`*.uid`; rerun `--import`, don't commit fresh-import churn. **Stale-import trap (Greg v12):** run `--import` before ANY mix review (direct game runs use stale `.godot/imported` audio; CI imports fresh). Web build source lives in the separate `legacy` repo; legacy files stay here.

## Where things are
- Subject map (task -> files/doc), commands, harness modes, mix/stem, file roles, read/skip hints, subagent models: `docs/COMMANDS.md`.
- Code anchors: `docs/CODEMAP.md` (GDScript), `docs/CODEMAP_PY.md` (Python); file roles: `godot/hula/FILES.md`.
- Protocol/overrides: `docs/AGENT_PROTOCOL.md`; Git/CI/push/lessons: `docs/GIT_CI.md`; hero modelling: `blender/AGENTS.md`, full notes `blender/AGENTS_DETAIL.md`.

## Reply style
- Brief: at most three short lines (result, what changed, one question or next step). No walls of text or measurement lists unless asked.
- Solve quickly; don't loop. Lead with the outcome; numbers only when they change a decision or are asked.
- Don't report unpushed or uncommitted work unless asked. If the user asks you to stop repeating, give new facts and the next action only.

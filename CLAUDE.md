# CLAUDE.md

**Every session, follow the start list in `docs/AGENT_PROTOCOL.md` before acting.**

## Hard rules (the ones that keep getting skipped)
1. **Findings bank:** the moment you learn something major, append one record to your own bank (Wren `docs/findings/WREN.md`, Greg `docs/FINDINGS.md`) BEFORE your next reply. Do not wait for the end.
2. **No claims.** At session end, note in the `HANDOFF.md` Log what you worked on.
3. **End of session:** when the user ends it or asks for the handoff, run `python3 tools/session_check.py` and do every item in `docs/AGENT_PROTOCOL.md` > End of session. Tick each step in the reply; name any skipped one.
4. **Never push without the user's go-ahead.** `.md`-only pushes to `godot` build nothing; say "no build triggered".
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
Victory vocals: Patrick's lines (A4, A6, E0, E1, C0-C6, D2) are Piper speech; the rest (A0, A2, E2, E3, E3fin = the finale's last line, D0, D4, D6) are SoulX-Singer with a VocalSet reference (`CREDITS.md`, `tools/scratch/soulx/`). The Piper path: WORLD re-pitches each syllable to the melody (-24 semitones) and stretches vowels onto the beat. Lyrics: `godot/hula/data/data_lyrics.json` (clip id → text). Clips: `godot/hula/audio/vox/`; lead-in 0.15 s in `data_vox.json`. After pulling, run `godot --headless --import`.

## Compact instructions
When compacting, keep: the start list in `docs/AGENT_PROTOCOL.md` (including your own findings bank and `git log origin/godot -5`); `godot` as the source of truth (no pushes to `main` or `ccr-*` without go-ahead); claimed files; every user override in exact wording; the current task, branch, and any unpushed or unverified work.

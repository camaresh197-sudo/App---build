#!/usr/bin/env bash
# SessionStart hook (startup, clear, compact): put the start cards and live git state in context,
# so a session never spends a turn re-reading them. RESUME.md is skipped after compact. Output stays ~2 KB.
cd "${CLAUDE_PROJECT_DIR:-.}" 2>/dev/null || exit 0
src=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("source",""))' 2>/dev/null)
# after /compact the summary already has the task and next step: RESUME.md would repeat an older snapshot
if [ "$src" != "compact" ]; then echo "== RESUME.md"; cat RESUME.md 2>/dev/null; echo; fi
echo "== START.md"; cat START.md 2>/dev/null
echo; echo "== git"; echo "branch: $(git branch --show-current 2>/dev/null)"
u=$(git log --oneline origin/godot..HEAD 2>/dev/null | head -5); echo "unpushed: ${u:-none}"
d=$(git status --short 2>/dev/null | head -8); echo "uncommitted: ${d:-none}"
exit 0

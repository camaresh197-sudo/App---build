#!/usr/bin/env bash
# SessionStart hook (startup, clear, compact): print the shared AGENTS.md rules,
# git state and recent commits, so no session spends a turn reading them. The commit log is the memory.
cd "${CLAUDE_PROJECT_DIR:-.}" 2>/dev/null || exit 0
src=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("source",""))' 2>/dev/null)
[ "$src" = "startup" ] && timeout 8 git fetch -q origin godot 2>/dev/null
b=$(git branch --show-current 2>/dev/null)
ref=HEAD; [ "$b" != "godot" ] && git rev-parse -q --verify origin/godot >/dev/null && ref=origin/godot
cat AGENTS.md 2>/dev/null
echo
echo "== git: branch $b; recent ($ref):"; git log --oneline -5 "$ref" 2>/dev/null
u=$(git log --oneline origin/godot..HEAD 2>/dev/null | head -5); echo "unpushed: ${u:-none}"
d=$(git status --short 2>/dev/null | head -8); echo "uncommitted: ${d:-none}"
exit 0

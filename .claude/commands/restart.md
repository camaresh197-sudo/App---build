Quick restart: save work in progress so the chat can be cleared. The commit log is the memory.

1. Run `git status --short` and `git log origin/godot..HEAD --oneline`.
2. Commit any work in progress. The commit title says what was done; the body's first line is `Next: <the exact next step>`.
3. Push to godot only if every path is docs, tools or .claude (paths-ignore list). Otherwise leave it unpushed.
4. Reply with exactly one line: "Saved. Type /clear now." If something is unpushed because it would build, name it instead and do not prompt the clear.

Do not run the full end-of-session checklist; that is docs/END_OF_SESSION.md.

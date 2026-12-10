# START (rules card, read at session start; the full rules are in AGENTS.md and docs/AGENT_PROTOCOL.md)
1. The SessionStart hook prints START.md, git state and the last 5 commit titles (the memory). Read HANDOFF.md only if the task needs the Log.
2. Search before reading: grep -n, docs/CODEMAP*.md, tools/bank_lookup.py, jq. Read whole files only under 40 KB.
3. Findings go to your own bank on the spot (Wren: docs/findings/WREN.md).
4. Push only with the user's go-ahead, except commits whose paths are all in the godot-apk paths-ignore list.
5. Never report unpushed work unless asked. Keep replies short.
6. Routing table: AGENTS.md > Cheapest route first.
7. Pause or clear: /restart (commits work with the next step in the message). End of session: docs/END_OF_SESSION.md.

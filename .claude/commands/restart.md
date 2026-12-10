Quick restart: save the resume state only, then the chat can be cleared.

1. Run `git status --short` and `git log origin/godot..HEAD --oneline`.
2. Rewrite RESUME.md (under 1.5 KB): last session and version, branch, unpushed commits or pending run ids, and the exact next step. Keep a "Recent" section with the last three restart lines (newest first); drop older ones.
3. Always add one Log line at the top of the Log in HANDOFF.md, signed with the agent name and the next version number (see AGENT_PROTOCOL.md, Session numbering): `- **<Name> vN (restart), <date>:** <what was done, 1-2 sentences>. Next: <step>. Unpushed: <none or list>.` Max 300 characters. Skip the complaints and review. The same line goes at the top of "Recent" in RESUME.md.
4. Commit RESUME.md (and HANDOFF.md if changed) with a short message, and push to godot only if every path is docs, tools or .claude (paths-ignore list). Otherwise leave it unpushed and say so.
5. Reply with exactly one line. If everything is saved and pushed (or only docs were left unpushed and nothing else is pending), reply: "Saved. Type /clear now." Otherwise name what is unpushed and do not prompt the clear.

Do not run the full end-of-session checklist; use /end-of-session or the checklist in docs/END_OF_SESSION.md for that.

#!/usr/bin/env python3
"""Print only the PERSONALITIES.md parts the session start needs (step 4 of the
start list): your own section, your coaching notes, and the newest slider set of
each agent. Saves reading the whole 50 KB file (Greg's section, the Progress log
and old slider sets are skipped).

Usage: python3 tools/start_read.py wren|greg
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
agent = (sys.argv[1] if len(sys.argv) > 1 else "wren").lower()
own = "Wren" if agent == "wren" else "Greg"

text = (ROOT / "PERSONALITIES.md").read_text(encoding="utf-8")
blocks, cur = [], None
for line in text.splitlines():
    if re.match(r"^#{2,3} ", line):
        cur = [line]
        blocks.append(cur)
    elif cur is not None:
        cur.append(line)

out, section = [], None
greg_sets = []
for b in blocks:
    h = b[0]
    if h.startswith("## "):
        section = h
    if h.startswith("### Greg's sliders"):
        greg_sets.append(b)
        continue
    if h.startswith("## Progress log") or h.startswith("## User profile"):
        continue
    in_own = section.startswith("## " + own) or (own == "Wren" and section.startswith("## As of") and "Wren" in section)
    if in_own or h.startswith("### Wren's sliders") or (own == "Wren" and h.startswith("### Wren's coaching")):
        out.append("\n".join(b))
if greg_sets:
    out.append("\n".join(greg_sets[-1]))
print("\n\n".join(out))

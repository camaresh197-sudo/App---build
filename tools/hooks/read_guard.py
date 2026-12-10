#!/usr/bin/env python3
"""PreToolUse hook for Read: block a whole-file read of a big text file.

A Read with no `limit` on a file over 40 KB is refused with a hint: grep -n
for the spot (or use docs/CODEMAP.md / docs/CODEMAP_PY.md), then Read with
offset/limit. Images and PDFs pass. Set HULA_READ_GUARD=0 to turn it off.
"""
import json, os, sys

LIMIT = 40_000
PASS_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".ipynb"}

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
if os.environ.get("HULA_READ_GUARD") == "0":
    sys.exit(0)
inp = data.get("tool_input") or {}
path = inp.get("file_path") or ""
if inp.get("limit") or os.path.splitext(path)[1].lower() in PASS_EXT:
    sys.exit(0)
try:
    size = os.path.getsize(path)
except OSError:
    sys.exit(0)
if size > LIMIT:
    rel = os.path.relpath(path, os.getcwd())
    print(f"{rel} is {size // 1000} KB (~{size // 4000}k tokens). Find the spot first: "
          f"grep -n '<term>' {rel} (scripts: docs/CODEMAP.md, big tools: docs/CODEMAP_PY.md; "
          f"findings: tools/bank_lookup.py; JSON: jq), then Read with offset and limit.",
          file=sys.stderr)
    sys.exit(2)
sys.exit(0)

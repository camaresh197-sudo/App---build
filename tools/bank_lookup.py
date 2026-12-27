#!/usr/bin/env python3
"""Print only the findings-bank records that match a query.

The bank is the single shared file docs/FINDINGS.md (Wren W###, Greg S###).
A record is one line starting with an ID such as W145| or S027|; header lines are skipped.

Usage:
  python3 tools/bank_lookup.py <term> [<term> ...]
  python3 tools/bank_lookup.py --domain game
  python3 tools/bank_lookup.py --id W145
  python3 tools/bank_lookup.py docs/FINDINGS.md <term>   # optional path, kept for old calls

A term matches when it appears (case-insensitive) anywhere in the record.
Several terms must all match (AND). --domain matches any '+' component of the
third field (so --domain game finds both "game" and "game+anim").
--id prints the single record with that ID.
More than 5 matches print compact (ID, date, domain, do: field; newest 20);
add --full to print every matching record whole.
"""
import os
import pathlib
import re
import sys

DEFAULT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "FINDINGS.md"
RECORD = re.compile(r"^[A-Z]\d{3}\|")

FULL_UPTO = 5      # this many matches or fewer print in full
COMPACT_MAX = 20   # compact mode shows the newest this many


def compact(rec):
    """ID date domain | the do: field (or the first fact), cut to 140 chars."""
    f = rec.split("|")
    body = "|".join(f[3:])
    i = body.find("do:")
    text = body[i + 3:] if i >= 0 else body
    text = re.split(r"[;|]", text, maxsplit=1)[0].replace("_", " ")
    return f"{f[0]} {f[1][5:] if len(f) > 1 else ''} {f[2] if len(f) > 2 else ''} | {text[:140]}"


def records(path):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if RECORD.match(line):
                yield line


def main(argv):
    args = argv[1:]
    full = "--full" in args
    args = [a for a in args if a != "--full"]
    path = DEFAULT
    mode = None
    if args and (args[0].endswith(".md") or os.path.exists(args[0])):
        path = pathlib.Path(args[0])
        args = args[1:]
    if args and args[0] in ("--domain", "--id"):
        mode = args[0]
        rest = args[1:]
    else:
        rest = args
    if not rest or (mode and not rest):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    out = []
    for rec in records(path):
        fields = rec.split("|")
        if mode == "--id":
            if fields[0] == rest[0]:
                out.append(rec)
        elif mode == "--domain":
            if len(fields) > 2 and rest[0] in fields[2].split("+"):
                out.append(rec)
        else:
            low = rec.lower()
            if all(t.lower() in low for t in rest):
                out.append(rec)
    if full or mode == "--id" or len(out) <= FULL_UPTO:
        for rec in out:
            print(rec)
    else:
        for rec in out[-COMPACT_MAX:]:
            print(compact(rec))
        hidden = max(0, len(out) - COMPACT_MAX)
        print(f"# {len(out)} matches, compact" + (f" (oldest {hidden} hidden)" if hidden else "")
              + ". Full record: --id <ID>. Narrow with more terms, or --full for everything.")
    if not out:
        print(f"no matching records in {path}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

#!/usr/bin/env python3
"""Print only the findings-bank records that match a query.

Usage:
  python3 tools/bank_lookup.py <bank> <term> [<term> ...]
  python3 tools/bank_lookup.py <bank> --domain game
  python3 tools/bank_lookup.py <bank> --id W145

<bank> is the agent's own bank: docs/findings/WREN.md (Wren) or
docs/FINDINGS.md (Greg). A record is one line starting with an ID such as
W145| or S027|. Header and digest lines are skipped.

A term matches when it appears (case-insensitive) anywhere in the record.
Several terms must all match (AND). --domain matches the third field.
--id prints the single record with that ID.
"""
import re
import sys

RECORD = re.compile(r"^[A-Z]\d{3}\|")


def records(path):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if RECORD.match(line):
                yield line


def main(argv):
    if len(argv) < 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    path, mode, rest = argv[1], argv[2], argv[3:]
    out = []
    for rec in records(path):
        fields = rec.split("|")
        if mode == "--id":
            if rest and fields[0] == rest[0]:
                out.append(rec)
        elif mode == "--domain":
            if rest and len(fields) > 2 and fields[2] == rest[0]:
                out.append(rec)
        else:
            terms = [mode] + rest
            low = rec.lower()
            if all(t.lower() in low for t in terms):
                out.append(rec)
    for rec in out:
        print(rec)
    if not out:
        print(f"no matching records in {path}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

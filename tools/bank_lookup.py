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
More than 5 matches print compact (ID, date, domain, do: field; newest 40);
add --full to print every matching record whole.
"""
import re
import sys

RECORD = re.compile(r"^[A-Z]\d{3}\|")


FULL_UPTO = 5      # this many matches or fewer print in full
COMPACT_MAX = 40   # compact mode shows the newest this many


def compact(rec):
    """ID date domain | the do: field (or the first fact), cut to 160 chars."""
    f = rec.split("|")
    body = "|".join(f[3:])
    i = body.find("do:")
    text = body[i + 3:] if i >= 0 else body
    text = re.split(r"[;|]", text, maxsplit=1)[0].replace("_", " ")
    return f"{f[0]} {f[1][5:] if len(f) > 1 else ''} {f[2] if len(f) > 2 else ''} | {text[:160]}"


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
    full = "--full" in argv
    argv = [a for a in argv if a != "--full"]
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

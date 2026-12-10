"""Rebuild the DIGEST block at the top of Wren's findings bank (docs/findings/WREN.md).

Session start reads the header and this digest only: one short line per record (its do:
field, or its first fact). Open a full record with grep when working on its subject:
    grep '^W145|' docs/findings/WREN.md
Records are never changed or deleted; only the '# Wnnn ...' digest lines are regenerated.

    python3 tools/bank_digest.py            # rewrite the digest in place
    python3 tools/bank_digest.py --check    # exit 1 if a record has no digest line
"""
import datetime, pathlib, re, sys

BANK = pathlib.Path(__file__).resolve().parent.parent / "docs/findings/WREN.md"
WIDTH = 110
REC = re.compile(r"^(W\d+)\|(\d{4}-(\d\d-\d\d))\|([^|]*)\|([^|]*)")


def digest_line(line):
    m = REC.match(line)
    rid, mmdd, domain, facts = m.group(1), m.group(3), m.group(4), m.group(5)
    parts = facts.split(";")
    do = next((p[3:] for p in parts if p.startswith("do:")), None)
    status = next((p.split(":", 1)[1] for p in parts if p.startswith("status:")), "")
    text = do or next((p for p in parts if not p.startswith(("pattern:", "status:"))), facts)
    text = text.replace("_", " ")
    if len(text) > WIDTH:
        text = text[:WIDTH - 1].rstrip() + "~"
    tag = f" [{status.replace('_', ' ')[:24]}]" if status else ""
    return f"# {rid} {mmdd} {domain}{tag} | {text}"


def main():
    lines = BANK.read_text(encoding="utf-8").splitlines()
    head, recs = [], []
    for ln in lines:
        if REC.match(ln):
            recs.append(ln)
        elif re.match(r"^# W\d+ ", ln) or ln.startswith(("# DIGEST", "# format: ID", "# grep '^Wnnn")) or not ln.strip():
            continue  # old digest lines and blanks: regenerated below
        elif not recs:
            head.append(ln)
    if "--check" in sys.argv:
        print(f"{len(recs)} records"); return
    out = head + [
        f"# DIGEST (generated {datetime.date.today()} by tools/bank_digest.py; records below are the source).",
        "# format: ID mm-dd domain [status] | do: field or first fact. Do not read the bank at start: query it with tools/bank_lookup.py;",
        "# grep '^Wnnn|' for the full record when you work on its subject.",
    ] + [digest_line(r) for r in recs] + [""] + recs
    BANK.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"digest: {len(recs)} records, {sum(len(digest_line(r)) + 1 for r in recs)} chars")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Session checklist checker for Wren/Greg (docs/AGENT_PROTOCOL.md, docs/END_OF_SESSION.md).

Checks the parts of the end-of-session checklist a script can see. It cannot judge
whether a finding is real or a review is honest; it only checks that the pieces exist.

  python3 tools/session_check.py                  # full end-of-session check for your agent
  python3 tools/session_check.py --set-agent greg # once per session: record who is running
  python3 tools/session_check.py --agent greg     # force one agent (default: auto)
  python3 tools/session_check.py --bank-only      # mid-session: shared bank has a record of yours dated today
  python3 tools/session_check.py --hook           # Stop hook (reads JSON on stdin); same for both agents
  python3 tools/session_check.py --scaffold       # print the HANDOFF.md Log entry skeleton
  python3 tools/session_check.py --close --message "Wren v22 session close" --version N
                                                  # after the writing: checks, commits the doc files, pushes to godot

Agent resolution (default --agent auto): $AGENT env, then .claude/.agent (written by
--set-agent, gitignored), then wren. So both agents and the hook run the same command.
Findings bank: one shared file, docs/FINDINGS.md (Wren W###, Greg S###).

Exit 0 = pass, 1 = fail. In --hook mode a failure prints {"decision":"block",...} and exits 0.
Hook rules: a reply containing a line starting "Found:" needs a bank record dated today;
a last user message that ends the session (end session, write the handoff, goodbye...) needs the full checklist.
Dates use America/New_York (the user's zone); override with --date YYYY-MM-DD.
"""
import argparse, json, os, pathlib, re, subprocess, sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANK = "docs/FINDINGS.md"
AGENTS = ("wren", "greg")
PREFIX = {"wren": "W", "greg": "S"}
END_RE = re.compile(r"end (the |this )?session|session (is )?(over|done|ending)|write (to )?(the )?hand ?off|wrap (it )?up|goodbye|good night", re.I)


def today(override=None):
    if override:
        return override
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d")


def read(rel):
    try:
        return open(os.path.join(ROOT, rel), encoding="utf-8").read()
    except OSError:
        return ""


def git(*a):
    try:
        return subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=30).stdout.strip()
    except Exception:
        return ""


def log_entries(handoff, name):
    """Log entries signed by `name`, newest first: (version, date, text)."""
    out = []
    in_log = False
    cur = None
    for line in handoff.splitlines():
        if line.startswith("## Log"):
            in_log = True
            continue
        if in_log and line.startswith("## "):
            break
        if not in_log:
            continue
        if line.startswith("- **"):
            if cur:
                out.append(cur)
            m = re.match(r"- \*\*" + name + r" v(\d+) .*?\), (\d{4}-\d\d-\d\d)", line, re.I)
            cur = {"v": int(m.group(1)), "date": m.group(2), "text": line} if m else None
        elif cur is not None:
            cur["text"] += "\n" + line
    if cur:
        out.append(cur)
    return out


CACHE = os.path.join(ROOT, ".claude", ".session_version")
AGENT_FILE = os.path.join(ROOT, ".claude", ".agent")


def resolve_agent(arg):
    """auto -> $AGENT, then .claude/.agent, then wren."""
    if arg in AGENTS:
        return arg
    env = os.environ.get("AGENT", "").strip().lower()
    if env in AGENTS:
        return env
    try:
        with open(AGENT_FILE, encoding="utf-8") as f:
            who = f.read().strip().lower()
        if who in AGENTS:
            return who
    except OSError:
        pass
    return "wren"


def set_agent(who):
    os.makedirs(os.path.dirname(AGENT_FILE), exist_ok=True)
    with open(AGENT_FILE, "w", encoding="utf-8") as f:
        f.write(who + "\n")
    print("agent marker: %s (shared bank %s)" % (who, BANK))


def session_version(entries, date, session_id):
    """This session's number. Cached per session so writing the Log entry does not bump it:
    first look in a session starts at highest+1 and is remembered (.claude/.session_version, gitignored)."""
    try:
        c = json.load(open(CACHE))
    except (OSError, ValueError):
        c = {}
    fresh = (session_id and c.get("session") == session_id) or (not session_id and c.get("date") == date)
    if fresh and isinstance(c.get("version"), int):
        return c["version"]
    v = (max(e["v"] for e in entries) + 1) if entries else 1
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump({"session": session_id, "date": date, "version": v}, open(CACHE, "w"))
    except OSError:
        pass
    return v


def bank_records(bank_text):
    """(prefix, number, date, id) for every record line in the shared bank."""
    recs = []
    for line in bank_text.splitlines():
        m = re.match(r"^([WS])(\d{3})\|(\d{4}-\d\d-\d\d)\|", line)
        if m:
            recs.append((m.group(1), int(m.group(2)), m.group(3), m.group(1) + m.group(2)))
    return recs


def check_bank(agent, date, res):
    recs = bank_records(read(BANK))
    prefix = PREFIX.get(agent, "W")
    mine = [r for r in recs if r[0] == prefix]
    ids = [r[3] for r in recs]
    next_id = (max(r[1] for r in mine) + 1) if mine else 1
    res.append(("2. Findings bank has a %s record dated %s (%s)" % (prefix, date, BANK),
                any(r[2] == date for r in mine),
                "write one now (next id %s%03d); append or refine in place, never delete" % (prefix, next_id)))
    res.append(("Findings bank ids unique", len(ids) == len(set(ids)), "fix duplicate ids"))
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "codemap.py")], capture_output=True)
    stale = git("status", "--porcelain", "docs/CODEMAP.md", "docs/CODEMAP_PY.md").strip()
    res.append(("CODEMAP current (regenerated just now)", not stale, "commit the regenerated docs/CODEMAP*.md"))


def check_full(agent, date, version, res, session_id=None):
    name = agent.capitalize()
    handoff = read("HANDOFF.md")
    entries = log_entries(handoff, name)
    if version is None:
        version = session_version(entries, date, session_id)
    res.append(("Version this session: %s v%d" % (name, version), True, ""))
    mine = [e for e in entries if e["v"] == version]
    res.append(("1. HANDOFF.md Log entry signed '%s v%d', dated %s" % (name, version, date),
                bool(mine) and mine[0]["date"] == date, "add the entry (newest first, max 10 lines) with the date"))
    if mine:
        t = mine[0]["text"]
        res.append(("1. Log entry is at most 2000 chars (rule: 10 lines, ~200 each)", len(t) <= 2000,
                    "cut it to %d chars or less; detail goes to docs/HANDOFF_LOG.md" % 2000))
        m = re.search(r"\*\*Complaints:\*\*(.*?)(\*\*Review of the user:\*\*|\Z)", t, re.S)
        items = re.findall(r"\((\d)\)\s*(.+?)(?=\s*\(\d\)\s|\Z)", re.sub(r"\s+", " ", m.group(1)).strip()) if m else []
        res.append(("1. Log entry has exactly three complaints", len(items) == 3, "end the entry with (1) (2) (3) complaints"))
        bad = [i for i, c in items if not 10 <= len(c.split()) <= 15]
        res.append(("1. Each complaint is 10-15 words (rule in AGENT_PROTOCOL.md)", not bad,
                    "complaint(s) %s outside 10-15 words" % ",".join(bad)))
        res.append(("1. Log entry ends with 'Review of the user:'", "**Review of the user:**" in t, "add the review line"))
    check_bank(agent, date, res)
    dirty = [l for l in git("status", "--porcelain").splitlines() if l.strip() and not l.startswith("??")]
    res.append(("4. No uncommitted tracked changes", not dirty, "commit: %s" % "; ".join(dirty[:3])))
    ahead = git("rev-list", "--count", "origin/godot..HEAD")
    res.append(("4. Nothing unpushed on this branch vs origin/godot", ahead in ("", "0") or ahead == "0",
                "%s commit(s) unpushed" % ahead))
    trailer = "%s-Version: %d" % (name, version)
    res.append(("4. A recent commit carries '%s'" % trailer, trailer in git("log", "-15", "--format=%B"), "add the trailer to your commit"))


def scaffold(agent, date, version):
    name = agent.capitalize()
    v = "%s v%d" % (name, version)
    return "\n".join([
        "HANDOFF.md Log entry (newest first; fill the <...> parts):",
        "- **%s (<topic>), %s:** <what you did, files, commits>. Not done: <...>." % (v, date),
        "  **Complaints:** (1) <10-15 words>; (2) <...>; (3) <...>.",
        "  **Review of the user:** <one honest, specific line>.",
    ])


CLOSE_FILES = ["HANDOFF.md", "docs/AGENT_PROTOCOL.md", "docs/END_OF_SESSION.md", "docs/FINDINGS.md",
               "AGENTS.md", "blender/AGENTS.md", "tools/session_check.py", ".claude/settings.json"]


def close(agent, date, a):
    """Fast close: check, commit only the doc files, push to godot. Writing the Log is still yours."""
    res = []
    check_full(agent, date, a.version, res)
    # --close does the commit and push itself, so these two are its job, not a precondition.
    res = [r for r in res if not r[0].startswith(("4. No uncommitted", "4. Nothing unpushed"))]
    fails, text = report(res, agent)
    print(text)
    if fails:
        print("\n%d check(s) failed; fix and rerun --close. Nothing committed." % len(fails))
        return 1
    changed = [f for f in CLOSE_FILES if git("status", "--porcelain", "--", f).strip()]
    if changed:
        if not a.message:
            print("--message is required to commit %s" % ", ".join(changed))
            return 1
        git("add", "--", *changed)
        trailer = "\n\n%s-Version: %d\nClaude-Session: %s" % (agent.capitalize(), a.version or 0,
                  os.environ.get("CLAUDE_SESSION_URL", "https://claude.ai/code/session_01AyF4c3tzX568WEa5bYQPvz"))
        subprocess.run(["git", "-C", ROOT, "commit", "-q", "-m", a.message + trailer], check=True)
        print("committed: %s" % git("log", "-1", "--format=%h %s").strip())
    subprocess.run(["git", "-C", ROOT, "fetch", "-q", "origin", "godot"], check=True)
    behind = git("rev-list", "--count", "HEAD..origin/godot").strip()
    if behind not in ("", "0"):
        print("godot is %s commit(s) ahead of this branch; not pushed. Merge or ask." % behind)
        return 1
    subprocess.run(["git", "-C", ROOT, "push", "-q", "origin", "HEAD:godot"], check=True)
    print("pushed: %s (doc-only: no build triggered)" % git("rev-parse", "--short", "HEAD").strip())
    return 0


def manual(agent):
    return [
        "Not checkable by script, do and say them: step 3 lessons, step 5 run id or 'no build triggered', "
        "step 6 chat post (goodbye, session review, three complaints, user review), step 7 name what is not saved.",
    ]


def report(res, agent, as_text=True):
    fails = [r for r in res if not r[1]]
    lines = ["[%s] %s%s" % ("ok" if ok else "FAIL", label, "" if ok else "  -> " + hint) for label, ok, hint in res]
    return fails, "\n".join(lines)


def last_texts(path):
    """(last user text, last assistant text) from a Claude Code transcript jsonl; ('','') if unreadable."""
    user = asst = ""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                msg = o.get("message") or {}
                role = msg.get("role") or o.get("type")
                c = msg.get("content")
                if isinstance(c, list):
                    c = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
                if not isinstance(c, str) or not c.strip():
                    continue
                if role == "user" and not c.lstrip().startswith("<"):
                    user = c
                elif role == "assistant":
                    asst = c
    except OSError:
        pass
    return user, asst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", default="auto", choices=["auto", "wren", "greg"])
    ap.add_argument("--set-agent", choices=["wren", "greg"])
    ap.add_argument("--version", type=int)
    ap.add_argument("--date")
    ap.add_argument("--bank-only", action="store_true")
    ap.add_argument("--hook", action="store_true")
    ap.add_argument("--scaffold", action="store_true")
    ap.add_argument("--close", action="store_true")
    ap.add_argument("--message")
    a = ap.parse_args()
    if a.set_agent:
        set_agent(a.set_agent)
        return 0
    agent = resolve_agent(a.agent)
    date = today(a.date)
    res = []

    if a.scaffold:
        entries = log_entries(read("HANDOFF.md"), agent.capitalize())
        version = a.version or session_version(entries, date, os.environ.get("CLAUDE_SESSION_ID", ""))
        print(scaffold(agent, date, version))
        return 0

    if a.hook:
        try:
            data = json.load(sys.stdin)
        except ValueError:
            data = {}
        if data.get("stop_hook_active"):
            return 0
        user, asst = last_texts(data.get("transcript_path", ""))
        if re.search(r"^\s*\**Found\**:", asst, re.M):
            check_bank(agent, date, res)
        if END_RE.search(user):
            check_full(agent, date, a.version, res, data.get("session_id"))
        fails, text = report(res, agent)
        if fails:
            print(json.dumps({"decision": "block", "reason":
                              "Session checklist (tools/session_check.py) failed. Fix these, then finish:\n" + text + "\n" + "\n".join(manual(agent))}))
        return 0

    if a.close:
        return close(agent, date, a)
    if a.bank_only:
        check_bank(agent, date, res)
    else:
        check_full(agent, date, a.version, res)
    fails, text = report(res, agent)
    print(text)
    if not a.bank_only:
        print("\n" + "\n".join(manual(agent)))
    print("\n%d check(s) failed." % len(fails) if fails else "\nAll scripted checks passed.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

"""Command line onto the catalogue.

    python -m games sync [psn] [steam] [pages]   read the stores now (what a nightly cron runs)
    python -m games rebuild                      match the two stores again, remake the search table
    python -m games link <psn-id> <appid|none>   say by hand which Steam game a PlayStation product is
    python -m games search '<json>' [--ledger FILE] [--include-ledger]
                                                 search, e.g. '{"platform": "ps5", "on_sale": true, "max_price": 15}'
                                                 or '{"language": "German", "language_as": "voice"}'
    python -m games detail <#id or name> [--offline]
                                                 one game; prices checked on the stores unless --offline

The ledger is what you have already played: a JSON list of
{"title", "verdict", "series"?, "hide"?} or a markdown list ("- Title: verdict").
An entry is left out of a search and named, unless it has "hide": false (a game
you want and have not played yet). GAMES_LEDGER sets a default file.
"""
import json
import os
import re
import sys

from games import db, match, report, sync


def load_ledger_text(text: str) -> list[dict]:
    """A markdown list of titles, one per line: `- Title` or `- Title: verdict`."""
    out = []
    for line in text.splitlines():
        m = re.match(r"^\s*[-*]\s+(.+?)\s*$", line)
        if not m:
            continue
        title, _, verdict = m.group(1).partition(": ")
        out.append({"title": title.strip(), "verdict": verdict.strip() or "in the ledger", "series": False, "hide": True})
    return out


def load_ledger(path: str | None) -> list[dict]:
    """The ledger file as `query.search` takes it, or [] without one."""
    if not path:
        return []
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if path.lower().endswith(".json"):
        return [{"title": str(e["title"]), "verdict": str(e.get("verdict") or "in the ledger"),
                 "series": bool(e.get("series", False)), "hide": bool(e.get("hide", True))}
                for e in json.loads(text)]
    return load_ledger_text(text)


def _option(args: list[str], name: str) -> str | None:
    if name in args:
        i = args.index(name)
        value = args[i + 1] if i + 1 < len(args) else None
        del args[i:i + 2]
        return value
    return None


def main(argv: list[str]) -> int:
    a = list(argv)
    if not a or a[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if a[0] == "sync":
        return sync.main(a[1:])
    if a[0] == "rebuild":
        print("matched:", match.run(db.connect()))
        return 0
    if a[0] == "link" and len(a) == 3:
        print(match.link(db.connect(), a[1], None if a[2].lower() == "none" else int(a[2])))
        return 0
    if a[0] == "search":
        include = "--include-ledger" in a
        if include:
            a.remove("--include-ledger")
        entries = load_ledger(_option(a, "--ledger") or os.environ.get("GAMES_LEDGER"))
        if include:
            entries = [{**e, "hide": False} for e in entries if not e["series"]]
        filters = json.loads(" ".join(a[1:]) or "{}")
        print(report.search(ledger=entries, **filters))
        return 0
    if a[0] == "detail" and a[1:]:
        live = "--offline" not in a
        print(report.detail(" ".join(x for x in a[1:] if x != "--offline"), live=live))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

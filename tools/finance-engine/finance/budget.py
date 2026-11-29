"""What a project cost: the plan in its notes against the payments attached to it.

The plan is a `## Budget` table in the project's notes, one row per thing to
be paid for. The fact is not typed anywhere: it is the ledger's entries
attached to the project, read each time, so a refund or a correction shows
without anyone editing the notes.

Which entries are attached is kept by the caller (a table, a file); this
module is handed them as (entry id, row item or None) pairs.

    | Item               | Date       | Category         | Plan    | Status | Note        |
    |--------------------|------------|------------------|---------|--------|-------------|
    | Flights x2         | 2026-10-30 | Travel / Tickets | 270 EUR | paid   | 11:15       |

Item and Plan are required. Status is open, part or paid: what is left of a
row is nothing once it is paid, else its plan less what is attached to it.
"""

import re
from dataclasses import dataclass, field

from finance import config

HEADING = "budget"
COLUMNS = ("item", "date", "category", "plan", "status", "note")
REQUIRED = ("item", "plan")
STATUSES = ("open", "part", "paid")
NOT_IN_PLAN = "Not in the plan"

_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:\s*(?:\.\.|–|—|-)\s*(\d{4}-\d{2}-\d{2}))?$")
_MONEY = re.compile(r"^~?\s*([\d][\d\s .,]*)\s*([A-Za-z]{3})$")


@dataclass
class Row:
    item: str
    plan: tuple | None = None          # (amount, currency)
    date: str = ""                     # the first day, YYYY-MM-DD
    until: str = ""                    # the last, when the row spans days
    category: str = ""
    status: str = "open"
    note: str = ""


@dataclass
class Plan:
    rows: list = field(default_factory=list)
    problems: list = field(default_factory=list)
    present: bool = False              # the notes have a Budget section at all


def section(text: str) -> str | None:
    """The body of the `## Budget` section, or None."""
    m = re.search(r"^##\s+budget\s*$", text or "", flags=re.MULTILINE | re.IGNORECASE)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(r"^##\s", rest, flags=re.MULTILINE)
    return rest[:nxt.start()] if nxt else rest


def _cells(line: str) -> list:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def _number(text: str) -> float:
    s = text.replace(" ", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", s) else s.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")          # 35.365, as some banks print thousands
    return float(s)


def parse_money(text: str):
    """'270 EUR' -> (270.0, 'EUR'); '' or '—' -> None; anything else -> ValueError."""
    t = (text or "").strip()
    if t in ("", "—", "-", "–"):
        return None
    m = _MONEY.match(t)
    if not m:
        raise ValueError(t)
    return _number(m.group(1)), m.group(2).upper()


def parse(text: str) -> Plan:
    """The Budget table of a project's notes. Problems are collected, not raised."""
    plan = Plan()
    body = section(text)
    if body is None:
        return plan
    plan.present = True
    lines = [l for l in body.splitlines() if l.strip().startswith("|")]
    if not lines:
        plan.problems.append("The Budget section has no table. It is a markdown table with the columns "
                             + ", ".join(c.capitalize() for c in COLUMNS) + ".")
        return plan
    head = [c.lower() for c in _cells(lines[0])]
    unknown = [c for c in head if c not in COLUMNS]
    if unknown:
        plan.problems.append(f"The Budget table has a column {', '.join(repr(c) for c in unknown)}; its columns are "
                             + ", ".join(c.capitalize() for c in COLUMNS) + ".")
    for c in REQUIRED:
        if c not in head:
            plan.problems.append(f"The Budget table needs a column '{c.capitalize()}'.")
    if plan.problems:
        return plan
    seen = set()
    for n, line in enumerate(lines[1:], 1):
        cells = _cells(line)
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        got = dict(zip(head, cells + [""] * (len(head) - len(cells))))
        item = got.get("item", "")
        if not item:
            plan.problems.append(f"Budget row {n} has no Item.")
            continue
        if item.lower() in seen:
            plan.problems.append(f"Two Budget rows are called '{item}'; an item names one row.")
        seen.add(item.lower())
        row = Row(item=item, category=got.get("category", ""), note=got.get("note", ""))
        try:
            row.plan = parse_money(got.get("plan", ""))
        except ValueError:
            plan.problems.append(f"Budget row '{item}': the Plan '{got.get('plan')}' is not an amount and a "
                                 "currency, like '270 EUR' or '35 000 RSD'.")
        d = got.get("date", "")
        if d:
            m = _DATE.match(d)
            if not m:
                plan.problems.append(f"Budget row '{item}': the Date '{d}' is not YYYY-MM-DD, or two of them "
                                     "joined by '..'.")
            else:
                row.date, row.until = m.group(1), m.group(2) or ""
        s = (got.get("status", "") or "open").lower()
        if s not in STATUSES:
            plan.problems.append(f"Budget row '{item}': the Status '{s}' is not one of {', '.join(STATUSES)}.")
        else:
            row.status = s
        plan.rows.append(row)
    return plan


def check(text: str) -> list:
    """What is wrong with a notes file's Budget table; empty when nothing is, or there is none."""
    return parse(text).problems


def match_item(rows, said: str):
    """The row an agent meant by `said`: exact, else the one row whose item starts with or contains it."""
    s = (said or "").strip().lower()
    if not s:
        return None, []
    exact = [r for r in rows if r.item.lower() == s]
    if exact:
        return exact[0], []
    hits = [r for r in rows if r.item.lower().startswith(s)] or [r for r in rows if s in r.item.lower()]
    if len(hits) == 1:
        return hits[0], []
    return None, hits


# ---------------------------------------------------------------- numbers


def entry_eur(book, t) -> float:
    """What an entry cost, in euros at its own month's rate. A refund is negative.
    A move to another account counts what left the first one: attaching it says
    the move was for the project."""
    _, day, o, oa, oi, n, na, ni = t[:8]
    if oa == na:
        return book.to_eur(o, oi, day) - book.to_eur(n, ni, day)
    return book.to_eur(o, oi, day)


def compute(plan: Plan, payments, book, today: str) -> dict:
    """Plan against fact. `payments` is [(entry_id, item or None)]."""
    tx = {t[0]: t for t in book.tx}
    rows = [{"item": r.item, "date": r.date, "until": r.until, "category": r.category, "status": r.status,
             "note": r.note, "plan_text": (f"{r.plan[0]:,.0f} {r.plan[1]}" if r.plan else ""),
             "plan": 0.0, "fact": 0.0, "left": 0.0, "payments": []} for r in plan.rows]
    index = {r["item"].lower(): r for r in rows}
    problems = list(plan.problems)
    for r, out in zip(plan.rows, rows):
        if r.plan:
            amount, cur = r.plan
            if cur not in book._code:
                problems.append(f"Budget row '{r.item}': no currency '{cur}' in Zenmoney.")
                continue
            out["plan"] = book.money_eur(amount, cur, (r.date or today)[:7])
    unplanned, missing = [], []
    for entry_id, item in payments:
        t = tx.get(entry_id)
        if t is None:
            missing.append({"id": entry_id, "item": item})
            continue
        p = {"id": entry_id, "date": t[1], "eur": entry_eur(book, t),
             "amount": _amount_text(book, t), "category": book.name(t[8]) if t[8] else "",
             "payee": t[9] or "", "comment": t[10] or "", "item": item or ""}
        target = index.get((item or "").lower())
        if target is None:
            p["was"] = item or ""
            unplanned.append(p)
        else:
            target["payments"].append(p)
            target["fact"] += p["eur"]
    for out in rows:
        out["payments"].sort(key=lambda p: p["date"])
        out["left"] = 0.0 if out["status"] == "paid" else max(out["plan"] - out["fact"], 0.0)
    unplanned.sort(key=lambda p: p["date"])
    fact = sum(r["fact"] for r in rows) + sum(p["eur"] for p in unplanned)
    plan_total = sum(r["plan"] for r in rows)
    left = sum(r["left"] for r in rows)
    cats = {}
    for r, src in zip(rows, plan.rows):
        if r["plan"]:
            cats.setdefault(_short(src.category) or "—", [0.0, 0.0])[0] += r["plan"]
    for p in [p for r in rows for p in r["payments"]] + unplanned:
        cats.setdefault(_short(p["category"]) or "no category", [0.0, 0.0])[1] += p["eur"]
    return {
        "present": plan.present,
        "rows": rows,
        "unplanned": unplanned,
        "missing": missing,
        "plan": plan_total, "fact": fact, "left": left, "expected": fact + left,
        "by_category": [{"category": k, "plan": v[0], "fact": v[1]} for k, v in sorted(cats.items())],
        "problems": problems,
    }


def _short(category: str) -> str:
    """'Travel/ Tickets' -> 'Travel / Tickets'; spaces around the slash tidied."""
    return re.sub(r"\s*/\s*", " / ", (category or "").strip())


def _amount_text(book, t) -> str:
    _, day, o, oa, oi, n, na, ni = t[:8]
    cur = lambda i: book._currency.get(i, "?")
    if oa != na:
        return f"{o:,.2f} {cur(oi)} → {book.account_title(na)}"
    if o > 0:
        return f"−{o:,.2f} {cur(oi)}"
    return f"+{n:,.2f} {cur(ni)}"


def _n(v: float) -> str:
    return f"{v:,.0f}"


def render(result: dict, max_payments: int = 60) -> list:
    """Lines for a model to read, under the project."""
    if not result["present"] and not result["unplanned"] and not result["missing"]:
        return []
    out = [f"Budget, in {config.SAVINGS} — plan {_n(result['plan'])} · spent {_n(result['fact'])} · left to pay "
           f"{_n(result['left'])} · expected in all {_n(result['expected'])}"]
    out += [f"  [{p}]" for p in result["problems"]]
    shown = 0
    for r in result["rows"]:
        when = r["date"] + (f"..{r['until']}" if r["until"] else "")
        out.append(f"  {r['item']}" + (f" · {when}" if when else "") + f" · {r['status']} · plan "
                   + (f"{_n(r['plan'])}" + (f" ({r['plan_text']})" if not r['plan_text'].endswith(config.SAVINGS) else "")
                      if r["plan_text"] else "—")
                   + f" · spent {_n(r['fact'])} · left {_n(r['left'])}"
                   + (f" · {r['category']}" if r["category"] else "") + (f" · {r['note']}" if r["note"] else ""))
        for p in r["payments"]:
            if shown < max_payments:
                out.append(f"      #{p['id'][:8]} {p['date']} {p['amount']} · {p['category']}"
                           + (f" · {p['payee']}" if p["payee"] else "") + (f" · {p['comment']}" if p["comment"] else ""))
            shown += 1
    if result["unplanned"]:
        k = len(result["unplanned"])
        out.append(f"  {NOT_IN_PLAN}: {k} payment{'s' if k != 1 else ''}, "
                   f"{_n(sum(p['eur'] for p in result['unplanned']))} {config.SAVINGS}")
        for p in result["unplanned"]:
            if shown < max_payments:
                out.append(f"      #{p['id'][:8]} {p['date']} {p['amount']} · {p['category']}"
                           + (f" · {p['payee']}" if p["payee"] else "") + (f" · {p['comment']}" if p["comment"] else "")
                           + (f" · was attached to '{p['was']}', which no row is called now" if p.get("was") else ""))
            shown += 1
    if shown > max_payments:
        out.append(f"  [CUT: {shown - max_payments} more payments not listed. The totals cover all of them.]")
    if result["missing"]:
        out.append(f"  [{len(result['missing'])} attached payments are no longer in Zenmoney — deleted there: "
                   + ", ".join("#" + m["id"][:8] for m in result["missing"])
                   + ". Detach them with finance_log(entries=[{entry, project: 'none'}]).]")
    if result["by_category"]:
        out.append("  By category, plan / spent: " + " · ".join(
            f"{c['category']} {_n(c['plan'])} / {_n(c['fact'])}" for c in result["by_category"]))
    return out

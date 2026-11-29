"""The plan's monthly lines, written into Zenmoney's own budgets.

Zenmoney has a budget per category per month, and it is what the family sees
in the app while they spend. Keeping those numbers by hand means copying each
change from the plan. This copies them: the plan file is the authority,
Zenmoney's budget for the month is its mirror.

Only what is unambiguous is written:

  * a **monthly** line of the plan, whose name is exactly one Zenmoney
    category. Its budget for the month becomes the plan's amount for that
    month, in the local currency.
  * An **annual** line has no month to be written into, and is left as it
    was set. So is everything the plan does not name.
  * A budget on a group (a top-level category with children that the plan
    budgets separately) is never touched: whether it is a total or a
    remainder is the user's arrangement, and guessing breaks it.

`compare` is pure and says what differs; `push` writes those rows and nothing
else. Zenmoney refuses a partial object, so a row is sent whole.
"""

import datetime
import time

from finance import mirror

ZERO_TAG = "00000000-0000-0000-0000-000000000000"


def fetch() -> tuple:
    """(budget rows, users, reminder markers) as Zenmoney holds them now. The
    mirror keeps none of these — they are few and are asked for when needed."""
    answer = mirror._post({"currentClientTimestamp": int(time.time()), "serverTimestamp": 0,
                           "forceFetch": ["budget", "user", "reminderMarker"]})
    return answer.get("budget") or [], answer.get("user") or [], answer.get("reminderMarker") or []


def scheduled(markers: list, tag: str, start: str, end: str) -> float:
    """What Zenmoney's scheduled payments (reminders) add to a category's plan
    in a budget month: every marker of the month, planned or already processed.

    The app's plan for a category is its budget row **plus** these, unless the
    row is locked (`outcomeLock`). Without taking them off, a monthly rent with
    a reminder is planned twice: the app shows double the rent as the month's
    plan, and a sync writes the row back after a hand fix."""
    return sum((m.get("outcome") or 0) for m in markers
               if tag in (m.get("tag") or []) and start <= (m.get("date") or "") <= end
               and m.get("state") in ("planned", "processed"))


def app_spent(book, tags, start: str, end: str) -> float:
    """What Zenmoney's own Plans screen counts as spent in these categories,
    in the local currency: purchases on accounts marked "in balance", money
    out only (a refund is not netted), at Zenmoney's own rates. Checked
    against figures read off the app; it is not how the budget counts."""
    ins, rsd, total = book.instruments, book._rsd, 0.0
    for _, day, o, oa, oi, n, na, ni, tag, _, _ in book.tx:
        if start <= day <= end and tag in tags and oa == na and o > 0 and book.accounts[oa].get("inBalance"):
            total += o * ins[oi]["rate"] / ins[rsd]["rate"] if oi in ins else o
    return total


def compare(book, rows: list, month: str, start_day: int | None = None, markers: list = ()) -> list:
    """What Zenmoney's budget for `month` ('2026-10', the budget month that
    starts on `start_day` of it) should be, against what it is.

    Returns [{name, tag, line, plan, zen, row}], one per monthly line that can
    be mirrored. `line` is the plan's amount; `plan` is what is written. For
    the budget month under way the two differ by how differently the app
    counts: `plan = line − what the budget has spent + what the app has
    spent`, so that what the app shows as left is what the budget has left.
    Without it the two drift apart.

    For any month, what Zenmoney's reminders already put into the category's
    plan (`scheduled`) is taken off the row, unless the row is locked, so the
    app's plan is the plan and a payment is never planned twice.
    """
    year, mon = int(month[:4]), int(month[5:7])
    sd = start_day or book.month_start
    date_ = f"{month}-01"
    start = f"{month}-{sd:02d}"
    y2, m2 = (year + 1, 1) if mon == 12 else (year, mon + 1)
    end_month = (datetime.date(y2, m2, sd) - datetime.timedelta(days=1)).isoformat()
    today = book.today.isoformat()
    running = start <= today <= end_month
    have = {r.get("tag"): r for r in rows if r.get("date") == date_}
    full = {name: tag for tag, name in book._names.items()}
    lines = book._line_tags(year)
    out = []
    for name in book.plan.names("monthly", year):
        tag = full.get(name)
        if not tag:
            continue                              # a line made of several categories, or a group
        amt = book.plan.monthly_amount(name, year, mon)
        line = round(book.money_rsd(amt[0], amt[1], month)) if amt else 0
        plan = line
        if running and amt:
            tags = lines[("monthly", name)]
            plan = round(line - book.spent(tags, start, today)[0] + app_spent(book, tags, start, today))
        row = have.get(tag)
        if not (row or {}).get("outcomeLock"):
            plan = round(plan - scheduled(markers, tag, start, end_month))
        out.append({"name": name, "tag": tag, "line": line, "plan": plan,
                    "zen": round((row or {}).get("outcome") or 0), "row": row})
    return out


def current_month(today, start_day: int) -> str:
    """The budget month a day belongs to, as Zenmoney names it.

    A budget month can start on any day (`monthStartDay`, say the 8th, when
    the salary comes), and Zenmoney calls the month that starts on 8 October
    "October". So the 3rd of November is still October.
    """
    y, m = today.year, today.month
    if today.day < (start_day or 1):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return f"{y}-{m:02d}"


def follow(book, names) -> tuple:
    """After the plan changed: make Zenmoney's budget for the current budget
    month say the same, for these lines. Only the current month — the months
    behind are history, and the ones ahead are written when they come.
    Returns (month, [lines written])."""
    fetched = fetch()
    start = next((u.get("monthStartDay") for u in fetched[1] if not u.get("parent")), None) or 1
    month = current_month(book.today, start)
    return month, push(book, month, only=set(names), fetched=fetched, start_day=start)


def push(book, month: str, only=None, fetched=None, start_day: int | None = None) -> list:
    """Write the differing rows. `only` limits it to these line names.
    Returns the lines written, as compare() gave them."""
    rows, users, markers = fetched or fetch()
    owner = next((u["id"] for u in users if not u.get("parent")), None) or (users[0]["id"] if users else None)
    todo = [d for d in compare(book, rows, month, start_day, markers)
            if d["plan"] != d["zen"] and (only is None or d["name"] in only)]
    if not todo:
        return []
    now = int(time.time())
    send = []
    for d in todo:
        row = dict(d["row"]) if d["row"] else {
            "user": owner, "tag": d["tag"], "date": f"{month}-01", "income": 0, "incomeLock": False,
            "isIncomeForecast": False, "isOutcomeForecast": False, "outcomeLock": False}
        row.update(outcome=d["plan"], changed=now)
        send.append(row)
    conn = mirror.connect()
    try:
        since = int(mirror._state(conn, "server_timestamp", 0) or 0)
        answer = mirror._post({"currentClientTimestamp": now, "serverTimestamp": since, "budget": send})
        conn.execute("BEGIN IMMEDIATE")
        mirror.apply(conn, answer)
        mirror._set_state(conn, "server_timestamp", answer["serverTimestamp"])
        conn.commit()
    finally:
        conn.close()
    return todo

"""What the numbers look like as text, for a model to read and for a person to read after it.

Compact, never JSON. Every view says what it is as of, names what it could
not do, and never comes back empty-handed. Amounts are in the savings
currency (`S`) unless marked; monthly lines are shown in the local one (`L`).
"""

import re
from datetime import date

from finance import config, mirror, numbers, plan as plan_file

VIEWS = ("status", "pnl", "category", "transactions", "debts")
MAX_ROWS = 80
S, L = config.SAVINGS, config.LOCAL


def _n(v: float) -> str:
    return f"{v:,.0f}"


def _pct(fact: float, plan: float) -> str:
    return f"{fact / plan:.0%}" if plan else "—"


def _book():
    """(book, note). The note is one sentence when the copy is stale."""
    note = mirror.refresh()
    conn = mirror.connect()
    try:
        return numbers.Book(conn, plan_file.load(), config.local_now().date()), note
    finally:
        conn.close()


def _head(book, note: str) -> list:
    out = [note] if note else []
    if book.plan.missing:
        out.append(f"[There is no plan yet: {config.PLAN_FILE} does not exist. Fact is "
                   "shown without plan.]")
    out += [f"[{p}]" for p in dict.fromkeys(book.problems)]
    return out


def _period(period: str | None, today: date) -> tuple:
    """A year, a month, or two dates -> (start, end, label). Default: this year."""
    p = (period or str(today.year)).strip()
    if re.fullmatch(r"\d{4}", p):
        return f"{p}-01-01", f"{p}-12-31", p
    if re.fullmatch(r"\d{4}-\d{2}", p):
        return f"{p}-01", f"{p}-31", p
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})\s*(?:\.\.|to|–|—)\s*(\d{4}-\d{2}-\d{2})", p)
    if m:
        return m.group(1), m.group(2), f"{m.group(1)} to {m.group(2)}"
    raise ValueError(f"`period` is a year (2026), a month (2026-09) or two dates "
                     f"(2026-09-01..2026-09-15); got '{period}'.")


# ---------------------------------------------------------------- status


def _forecast_lines(f: dict, less: float = 0.0, what: str = "") -> list:
    projected = f["projected"] - less
    gap = projected - f["target"]
    verdict = (f"{_n(gap)} {S} above the target" if gap >= 0 else f"{_n(-gap)} {S} short of the target")
    out = [f"Projected saved by 31 Dec {f['year']}: {_n(projected)} {S} of {_n(f['target'])} — {verdict}."]
    out.append(f"  saved so far                      {_n(f['saved']):>9}")
    rec = sum(v for _, v in f["receivable"])
    if f["receivable"]:
        who = ", ".join(f"{n.split(' / ')[-1]} {_n(v)}" for n, v in f["receivable"])
        out.append(f"  + loans expected back by 31 Dec   {_n(rec):>9}   ({who})")
    out.append(f"  + income still to come            {_n(f['income_left']):>9}   ({f['payments_left']} payments)")
    top_m = ", ".join(f"{n.split(' / ')[-1]} {_n(v)}" for n, v in sorted(f["monthly_left_lines"], key=lambda x: -x[1])[:4])
    out.append(f"  − monthly lines, to {f['horizon']}".ljust(36) + f"{_n(f['monthly_left']):>9}"
               + (f"   ({top_m})" if top_m else ""))
    left = sum(v for _, v in f["annual_left"])
    top = ", ".join(f"{n.split(' / ')[-1]} {_n(v)}" for n, v in sorted(f["annual_left"], key=lambda x: -x[1])[:4])
    out.append(f"  − annual lines not yet spent      {_n(left):>9}" + (f"   ({top})" if top else ""))
    spare = f["on_hand"] - f["covered"]
    out.append("  + money on hand, for the plan".ljust(36) + f"{_n(f['covered']):>9}   "
               + (f"({_n(f['on_hand'])} on hand; the {_n(spare)} over it is not saved)" if spare >= 1
                  else f"({_n(f['on_hand'])} on hand, all of it needed)"))
    if less:
        out.append(f"  − {what or 'this purchase'}".ljust(36) + f"{_n(less):>9}")
    out.append(f"At the pace of {f['run_window'][0]}…{f['run_window'][1]} instead of the plan "
               f"({_n(f['run_rate'])}/month): {_n(f['pace_projected'] - less)} {S}. This is not the forecast; "
               "the forecast is the line above, and it is the number to quote.")
    return out


def status() -> str:
    book, note = _book()
    out = _head(book, note)
    year = book.today.year
    p, f = book.pnl(year), book.forecast()
    out.append(f"Finance, {book.today.isoformat()}. Balances are Zenmoney's, so they are as right as "
               "the logging is.")
    out.append(f"Savings: {_n(p['savings'])} {S}. Saved this year: {_n(p['saved'])} of {_n(p['target'])} "
               f"({_pct(p['saved'], p['target'])}).")
    out += _forecast_lines(f)
    out.append(f"Income: {_n(p['income_fact'])} of {_n(p['income_plan'])} {S}, {p['income_payments']} payments."
               + (f" Other money in: {_n(p['other_inflows'])} {S}." if p["other_inflows"] >= 1 else ""))
    over = [m for m in p["monthly"] if m["avg_month_rsd"] and m["plan_month_rsd"]
            and m["avg_month_rsd"] > 1.1 * m["plan_month_rsd"]]
    if over:
        out.append(f"Monthly lines running over plan (average of completed months, {L}):")
        for m in sorted(over, key=lambda m: m["plan_month_rsd"] - m["avg_month_rsd"])[:6]:
            out.append(f"  {m['name']}: {_n(m['avg_month_rsd'])} against {_n(m['plan_month_rsd'])} "
                       f"({_pct(m['avg_month_rsd'], m['plan_month_rsd'])})")
    spent = [a for a in p["annual"] if a["fact_eur"] > a["plan_eur"]]
    if spent:
        out.append("Annual lines already over: " + ", ".join(
            f"{a['name'].split(' / ')[-1]} {_n(a['fact_eur'])}/{_n(a['plan_eur'])}" for a in spent) + f" {S}.")
    if p["unplanned"]:
        total = sum(u["fact_eur"] for u in p["unplanned"])
        out.append(f"Outside the plan this year: {_n(total)} {S} — " + ", ".join(
            f"{u['name'].split(' / ')[-1]} {_n(u['fact_eur'])}" for u in p["unplanned"][:5]) + ".")
    return "\n".join(out)


def whatif(amount: str, note: str | None = None) -> str:
    try:
        value, currency = plan_file.parse_money(amount)[0]
    except (ValueError, IndexError):
        return (f"NOT DONE. `amount` is a number and a currency, like '1000 {S}' or '120000 {L}'; "
                f"got '{amount}'.")
    try:
        book, stale = _book()
    except mirror.ZenError as e:
        return f"NOT DONE. {e}"
    out = _head(book, stale)
    f = book.forecast()
    cost = book.money_eur(value, currency, book.today.isoformat()[:7])
    label = (note or "this purchase") + (f" ({_n(value)} {currency})" if currency != S else "")
    before = f["projected"] - f["target"]
    out.append(f"Without it: {_n(f['projected'])} {S} saved by 31 Dec, "
               + (f"{_n(before)} above" if before >= 0 else f"{_n(-before)} short of")
               + f" the {_n(f['target'])} target.")
    out += _forecast_lines(f, cost, label)
    out.append("This is arithmetic on Zenmoney's balances and the plan, "
               "not advice. It assumes nothing else unplanned happens.")
    return "\n".join(out)


# ---------------------------------------------------------------- the P&L


def pnl(period: str | None = None) -> str:
    book, note = _book()
    try:
        year = int((period or str(book.today.year)).strip()[:4])
    except ValueError:
        return f"NOT DONE. `period` for the P&L is a year, like 2026; got '{period}'."
    p = book.pnl(year)
    out = _head(book, note)
    partial = year == book.today.year
    out.append(f"P&L {year}" + (f", to {p['asof']} ({p['months_done']} months completed)" if partial else "")
               + f". {S} unless marked.")
    out.append(f"Savings {_n(p['savings'])} (opened the year at {_n(p['savings_opening'])}). "
               f"Saved {_n(p['saved'])} of {_n(p['target'])} ({_pct(p['saved'], p['target'])}).")
    out.append(f"Income {_n(p['income_fact'])} of {_n(p['income_plan'])} ({_pct(p['income_fact'], p['income_plan'])})."
               + (f" Other money in {_n(p['other_inflows'])}." if p["other_inflows"] >= 1 else ""))

    mp, mf = sum(m["plan_year_eur"] for m in p["monthly"]), sum(m["fact_eur"] for m in p["monthly"])
    out.append(f"\nMonthly lines — fact {_n(mf)} of {_n(mp)} for the year ({_pct(mf, mp)}). "
               f"Per line: {L} a month, plan · average of completed months · the year so far in {S}")
    for m in p["monthly"]:
        avg = "—" if m["avg_month_rsd"] is None else _n(m["avg_month_rsd"])
        ratio = "" if not m["avg_month_rsd"] else f" ({_pct(m['avg_month_rsd'], m['plan_month_rsd'])})"
        out.append(f"  {m['name']}: {_n(m['plan_month_rsd'])} · {avg}{ratio} · {_n(m['fact_eur'])}")

    ap, af = sum(a["plan_eur"] for a in p["annual"]), sum(a["fact_eur"] for a in p["annual"])
    out.append(f"\nAnnual lines — fact {_n(af)} of {_n(ap)} ({_pct(af, ap)}). Per line: plan · fact")
    for a in p["annual"]:
        out.append(f"  {a['name']}: {_n(a['plan_eur'])} · {_n(a['fact_eur'])} ({_pct(a['fact_eur'], a['plan_eur'])})")

    if p["unplanned"]:
        up = sum(u["fact_eur"] for u in p["unplanned"])
        out.append(f"\nOutside the plan — {_n(up)}. Money that left the budget in a category with no line")
        for u in p["unplanned"]:
            if u["fact_eur"] >= 1:
                out.append(f"  {u['name']}: {_n(u['fact_eur'])}")
    else:
        up = 0.0
    left = p["income_fact"] + p["other_inflows"] - p["saved"] - mf - af - up
    out.append(f"\nUnexplained: {_n(left)} — money in, less saved, less everything above. It is the change "
               "in what sits in the accounts that are not savings, plus whatever was never logged.")
    return "\n".join(out)


# ---------------------------------------------------------------- drill-down


def _find_tags(book, category: str):
    """A category name -> (tag ids, the names matched). An empty result lists them all."""
    ids = book.resolve(category)
    return ids, sorted({book.name(i) for i in ids})


def _all_categories(book) -> str:
    return ", ".join(sorted(set(book._names.values())))


def by_category(name: str | None, period: str | None = None) -> str:
    book, note = _book()
    if not name:
        return "`category` is needed for this view. The categories are: " + _all_categories(book) + "."
    ids, names = _find_tags(book, name)
    if not ids:
        return f"No category matches '{name}'. The categories are: " + _all_categories(book) + "."
    try:
        year = int((period or str(book.today.year)).strip()[:4])
    except ValueError:
        return f"NOT DONE. `period` for a category is a year, like 2026; got '{period}'."
    out = _head(book, note)
    out.append(f"{', '.join(names)} — {year}, by month. {L} · {S}")
    plan_line = next((n for n in book.plan.names("monthly", year)
                      if book.resolve(n) and ids <= book.resolve(n)), None)
    total_r = total_e = 0.0
    for ym, rsd, eur in book.by_month(ids, year):
        if ym > book.today.isoformat()[:7]:
            break
        planned = book.plan.monthly_amount(plan_line, year, int(ym[5:])) if plan_line else None
        tail = f"   plan {_n(planned[0])} {planned[1]}" if planned and plan_line.lower() == name.strip().lower() else ""
        out.append(f"  {ym}: {_n(rsd)} · {_n(eur)}{tail}")
        total_r, total_e = total_r + rsd, total_e + eur
    out.append(f"  total: {_n(total_r)} · {_n(total_e)}")
    out.append("For the purchases behind a month, ask for view='transactions' with this category and "
               "period='YYYY-MM'.")
    return "\n".join(out)


def _account_hits(book, words: str) -> list:
    """Accounts the words name. An exact title wins over titles that contain the
    words, so "Cash" is that account even beside "Cash (partner)"."""
    w = words.strip().lower()
    exact = [i for i, a in book.accounts.items() if a["title"].strip().lower() == w]
    return exact or [i for i, a in book.accounts.items() if w and w in a["title"].lower()]


def transactions(period: str | None = None, category: str | None = None,
                 account: str | None = None, query: str | None = None) -> str:
    book, note = _book()
    try:
        start, end, label = _period(period or book.today.isoformat()[:7], book.today)
    except ValueError as e:
        return f"NOT DONE. {e}"
    tags = None
    said = [label]
    if category:
        tags, names = _find_tags(book, category)
        if not tags and category.strip().lower() not in ("none", "no category", numbers.NONE):
            return f"No category matches '{category}'. The categories are: " + _all_categories(book) + "."
        tags = tags or {numbers.NONE}
        said.append(", ".join(names) or "no category")
    acc = None
    if account:
        hits = _account_hits(book, account)
        if len(hits) != 1:
            return (f"'{account}' matches {len(hits)} accounts. The accounts are: "
                    + ", ".join(sorted(a["title"].strip() for a in book.accounts.values() if not a.get("archive"))) + ".")
        acc = hits[0]
        said.append(book.account_title(acc))
        if not period and book.accounts[acc].get("type") == "debt":
            # A loan is years old as often as not; this month would show nothing.
            start, end, said[0] = "0000-01-01", "9999-12-31", "all years"
    words = tuple(w for w in (query or "").lower().split() if w)
    if words:
        said.append(f"mentioning '{query}'")
    rows = book.transactions(start, end, tags, acc, words)
    out = _head(book, note)
    spent = sum(book.to_eur(t[2], t[4], t[1]) for t in rows if t[2] > 0 and t[3] == t[6])
    got = sum(book.to_eur(t[5], t[7], t[1]) for t in rows if t[5] > 0 and t[3] == t[6])
    moved = sum(1 for t in rows if t[3] != t[6])
    out.append(f"{len(rows)} transactions — {' · '.join(said)}. Spent {_n(spent)} {S}, received {_n(got)} {S}"
               + (f", {moved} transfers between accounts" if moved else "") + ". "
               "The #id at the start of a line is the entry's id.")
    for t in rows[:MAX_ROWS]:
        _, day, o, oa, oi, n, na, ni, tag, payee, comment = t
        cur = lambda i: book._currency.get(i, "?")
        if oa != na:
            what = f"{_n(o)} {cur(oi)} → {_n(n)} {cur(ni)}  {book.account_title(oa)} → {book.account_title(na)}"
        elif o > 0:
            what = f"−{o:,.2f} {cur(oi)}  {book.account_title(oa)}"
        else:
            what = f"+{n:,.2f} {cur(ni)}  {book.account_title(na)}"
        about = " · ".join(x for x in (book.name(tag) if tag else None, payee, comment) if x)
        out.append(f"  #{t[0][:8]}  {day}  {what}" + (f"  · {about}" if about else ""))
    if len(rows) > MAX_ROWS:
        out.append(f"[CUT: {len(rows) - MAX_ROWS} more, older than these. The totals above cover all "
                   f"{len(rows)}. For the rest ask for a shorter period or add a category or a word.]")
    if not rows:
        out.append("Nothing matched. Try a wider period, or drop the category or the words.")
    return "\n".join(out)


def debts(query: str | None = None) -> str:
    """Who owes what right now, per person, across all years — the app's Debts
    screen. A repayment is logged from here, under the name exactly as shown."""
    book, note = _book()
    rows = book.debts()
    words = tuple(w for w in (query or "").lower().split() if w)
    if words:
        rows = [r for r in rows if all(w in r[0].lower() for w in words)]
    open_ = [r for r in rows if r[1]]
    open_.sort(key=lambda r: -sum(abs(book.money_eur(v, c, book.today.isoformat()[:7]))
                                  for c, v in r[1].items()))
    out = _head(book, note)
    out.append(f"Debts, all years{f' — names with {query!r}' if words else ''}: {len(open_)} open, "
               f"{len(rows) - len(open_)} settled. Positive: they owe us; negative: we owe them.")
    for name, owed, last in open_:
        amounts = ", ".join(f"{v:+,.2f} {c}" for c, v in sorted(owed.items()))
        out.append(f"  {name}: {amounts}  (last move {last})")
    settled = sorted(r[0] for r in rows if not r[1])
    if settled:
        out.append("Settled: " + ", ".join(settled) + ".")
    if not rows:
        out.append("No one by that name has ever been in Debts." if words else "Nothing in Debts.")
    out.append("A repayment is a move out of the debt account, a loan a move into it, with the payee "
               "spelled exactly as above: Zenmoney tells people apart by that text, so a new spelling "
               "opens a second debt.")
    return "\n".join(out)


def view(view: str = "status", period: str | None = None, category: str | None = None,
         account: str | None = None, query: str | None = None) -> str:
    v = (view or "status").strip().lower()
    try:
        if v == "status":
            return status()
        if v == "pnl":
            return pnl(period)
        if v == "category":
            return by_category(category, period)
        if v == "transactions":
            return transactions(period, category, account, query)
        if v == "debts":
            return debts(query)
    except mirror.ZenError as e:
        return f"NOT DONE. {e}"
    return f"There is no view '{view}'. The views are: {' · '.join(VIEWS)}."

"""Every number, computed when asked from the copy of Zenmoney and the plan.

Nothing here is stored. The definitions, and the holes they close:

- **The perimeter is the family's accounts**, listed in the plan. Spending is
  money leaving one of them.
- **Savings is what sits in the savings accounts** (the plan's `savings:`, or
  else the accounts Zenmoney marks as savings) plus the deposits written in
  the plan.
- **A transfer out of the perimeter is spending.** A transfer to an account
  the plan names in `counts:` is spending in that category; the rest is a
  line of its own.
- **A category with no plan line is shown**, as unplanned.
- **A refund is money coming back into a spending category**, on the day it
  came back, and it reduces what was spent there. The purchase it refunds is
  left alone: nobody has to find it, and the month it happened in does not
  change. Nobody has to delete the purchase and re-enter the money as
  transfers.
- **Exchange rates are your own conversions**, averaged by month, rather
  than one typed rate a year.
- **A month is a calendar month.**

- **One category is neither spending nor income**: the one the plan names as
  `neutral`. It carries the other leg of a correction. Zenmoney will not let a
  transfer hold a category, so when money that came in as a transfer was
  really a refund, two entries say so — the refund, in its category, and the
  same amount out in the neutral one, which is taken off "other money in"
  rather than added to spending. The pair moves a sum from one meaning to
  another and changes no balance.

Two currencies carry the arithmetic: the local one the family spends in
(`config.LOCAL`, RSD by default) and the savings one the forecast is in
(`config.SAVINGS`, EUR by default). In the code they are called `rsd` and
`eur`; any other currency is converted through Zenmoney's own rates.

No date arithmetic is left to a model: this module does it.
"""

import calendar
import json
import re
from collections import defaultdict
from datetime import date, timedelta

from finance import config

OUT = "(transfers out of the budget)"     # money leaving the perimeter with no category
NONE = "(no category)"


def month_of(d: str) -> str:
    return d[:7]


def _add_months(ym: str, n: int) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    k = y * 12 + (m - 1) + n
    return f"{k // 12}-{k % 12 + 1:02d}"


class Book:
    """The copy of Zenmoney and the plan, read once, with the questions asked of them."""

    def __init__(self, conn, plan, today: date):
        self.plan, self.today = plan, today
        ent = defaultdict(dict)
        for kind, id_, data in conn.execute("SELECT kind, id, data FROM fin_entity"):
            ent[kind][id_] = json.loads(data)
        self.instruments = {int(k): v for k, v in ent["instrument"].items()}
        self.accounts = ent["account"]
        self.tags = ent["tag"]
        self.tx = conn.execute(
            "SELECT id, date, outcome, outcome_account, outcome_instrument, income, income_account, "
            "income_instrument, tag, payee, comment FROM fin_tx WHERE deleted = 0 ORDER BY date, created"
        ).fetchall()
        self.problems = list(plan.problems)
        self._by_title = {a["title"].strip(): id_ for id_, a in self.accounts.items()}
        self._names = {id_: self._full_name(t) for id_, t in self.tags.items()}
        self._currency = {i: v["shortTitle"] for i, v in self.instruments.items()}
        self._code = {v["shortTitle"]: i for i, v in self.instruments.items()}
        self._rates = self._conversion_rates()
        self._set_perimeter()
        self._flows_cache = None
        self._resolved = {}
        # Zenmoney marks every category as for spending, for income, or both.
        # Money arriving in one that is for spending only is a refund.
        self._spending_only = {i for i, t in self.tags.items()
                               if t.get("showOutcome", True) and not t.get("showIncome", False)}

    # ------------------------------------------------------------ names

    def _full_name(self, tag: dict) -> str:
        parent = self.tags.get(tag.get("parent") or "")
        return (f"{parent['title'].strip()} / " if parent else "") + tag["title"].strip()

    def name(self, key) -> str:
        return self._names.get(key, key)

    def account_title(self, id_) -> str:
        a = self.accounts.get(id_)
        return a["title"].strip() if a else "?"

    def resolve(self, name: str) -> set:
        """The categories a plan line covers, as tag ids.

        A full name is that category. A parent's name is the parent and all its
        children (`Travel` is `Travel` and `Travel / Tickets`). Failing both,
        a name that occurs inside: every category whose full name contains it. Nothing matched is an empty set, and the
        caller says so.
        """
        key = name.strip().lower()
        exact = {i for i, n in self._names.items() if n.lower() == key}
        if exact:
            ids = set(exact)
            for i in exact:
                ids |= {c for c, t in self.tags.items() if t.get("parent") == i}
            return ids
        return {i for i, n in self._names.items() if key in n.lower()}

    def _line_tags(self, year: int) -> dict:
        """{(kind, line name): tag ids} for a year. A category belongs to one line:
        the first that names it, monthly lines before annual ones."""
        if year in self._resolved:
            return self._resolved[year]
        out, taken = {}, set()
        for kind in ("monthly", "annual", "income"):
            for name in self.plan.names(kind, year):
                ids = self.resolve(name)
                if not ids:
                    self.problems.append(
                        f"The {year} plan line '{name}' matches no category in Zenmoney — it may have "
                        f"been renamed or deleted there. The categories are: "
                        f"{', '.join(sorted(set(self._names.values())))}.")
                out[(kind, name)] = ids - taken
                taken |= ids
        self._resolved[year] = out
        return out

    # ------------------------------------------------------------ money

    def _conversion_rates(self) -> dict:
        """Local currency per savings currency by month, from what was actually converted."""
        eur, rsd = None, None
        for i, c in self._currency.items():
            eur, rsd = (i if c == config.SAVINGS else eur), (i if c == config.LOCAL else rsd)
        self._eur, self._rsd = eur, rsd
        # A conversion far from Zenmoney's own rate is a mistyped transfer, not a rate.
        ins = self.instruments
        usual = ins[eur]["rate"] / ins[rsd]["rate"] if eur in ins and rsd in ins and ins[rsd]["rate"] else None
        sums = defaultdict(lambda: [0.0, 0.0])
        for t in self.tx:
            o, oi, n, ni = t[2], t[4], t[5], t[7]
            if not (o > 0 and n > 0) or t[3] == t[6]:
                continue
            if oi == eur and ni == rsd:
                e, r = o, n
            elif oi == rsd and ni == eur:
                e, r = n, o
            else:
                continue
            if usual is None or usual / 2 < r / e < usual * 2:
                sums[month_of(t[1])][0] += e
                sums[month_of(t[1])][1] += r
        return {m: r / e for m, (e, r) in sums.items() if e}

    def rate(self, ym: str) -> float:
        """Local per savings currency in a month: that month's, else the nearest earlier, else the nearest later."""
        if ym in self._rates:
            return self._rates[ym]
        earlier = [m for m in self._rates if m < ym]
        later = [m for m in self._rates if m > ym]
        if earlier:
            return self._rates[max(earlier)]
        if later:
            return self._rates[min(later)]
        return self.instruments[self._eur]["rate"] / self.instruments[self._rsd]["rate"]

    def to_rsd(self, amount: float, instrument: int, day: str) -> float:
        if instrument == self._rsd:
            return amount
        if instrument == self._eur:
            return amount * self.rate(month_of(day))
        ins = self.instruments.get(instrument)
        return amount * ins["rate"] / self.instruments[self._rsd]["rate"] if ins else amount

    def to_eur(self, amount: float, instrument: int, day: str) -> float:
        if instrument == self._eur:
            return amount
        return self.to_rsd(amount, instrument, day) / self.rate(month_of(day))

    def money_eur(self, value: float, currency: str, ym: str) -> float:
        return self.to_eur(value, self._code.get(currency, self._eur), ym + "-01")

    def money_rsd(self, value: float, currency: str, ym: str) -> float:
        return self.to_rsd(value, self._code.get(currency, self._rsd), ym + "-01")

    # ------------------------------------------------------------ perimeter

    def _set_perimeter(self):
        line = self.plan.perimeter()
        self.perimeter, self.counts_as, self.funded = set(), {}, {}
        if line is None:
            self.problems.append(
                "The plan does not say which accounts are in the budget (a line with "
                "`kind: perimeter` and `accounts:`). Every account Zenmoney counts in the "
                "balance is used instead.")
            self.perimeter = {i for i, a in self.accounts.items()
                              if a.get("inBalance") and not a.get("archive")}
        else:
            for title in (line.fields.get("accounts") or "").split(","):
                title = title.strip()
                if title in self._by_title:
                    self.perimeter.add(self._by_title[title])
                elif title:
                    self.problems.append(f"The plan lists the account '{title}', which Zenmoney does not have. "
                                         f"Its accounts: {', '.join(sorted(self._by_title))}.")
            # `counts: Partner cash = Partner / Pocket money` — a transfer to that
            # account is spending in that category.
            for pair in (line.fields.get("counts") or "").split(";"):
                if "=" not in pair:
                    continue
                acc, cat = (s.strip() for s in pair.split("=", 1))
                tag = next((i for i, n in self._names.items() if n.lower() == cat.lower()), None)
                if acc in self._by_title and tag:
                    self.counts_as[self._by_title[acc]] = tag
                else:
                    self.problems.append(f"The plan's `counts: {pair.strip()}` names an account or a "
                                         f"category Zenmoney does not have.")
            # `funded: Partner card from 2026-11-13` — an account outside the
            # budget that money is paid into for the family.
            for item in (line.fields.get("funded") or "").split(";"):
                if not item.strip():
                    continue
                m = re.fullmatch(r"\s*(.+?)\s+from\s+(\d{4}-\d{2}-\d{2})\s*", item)
                acc = m and self._by_title.get(m.group(1).strip())
                if acc is None or acc in self.perimeter:
                    self.problems.append(f"The plan's `funded: {item.strip()}` should name an account outside the "
                                         "budget and a first day, like `Partner card from 2026-11-13`.")
                else:
                    self.funded[acc] = m.group(2)
        # `savings: Savings account, ...` — what counts as saved. Without the
        # field, Zenmoney's own "savings" mark on an account decides.
        named = [t.strip() for t in ((line.fields.get("savings") if line else "") or "").split(",") if t.strip()]
        if named:
            self.savings_accounts = {self._by_title[t] for t in named if t in self._by_title}
            for t in named:
                if t not in self._by_title:
                    self.problems.append(f"The plan's `savings:` names the account '{t}', which Zenmoney does not have.")
        else:
            self.savings_accounts = {i for i in self.perimeter if self.accounts[i].get("savings")}
        self.debt_accounts = {i for i in self.perimeter if self.accounts[i].get("type") == "debt"}
        # `month_start: 8` — the day the budget month starts (Zenmoney's too).
        ms = ((line.fields.get("month_start") if line else "") or "1").strip()
        self.month_start = int(ms) if ms.isdigit() and 1 <= int(ms) <= 28 else 1
        if ms != str(self.month_start):
            self.problems.append(f"The plan's `month_start: {ms}` should be a day from 1 to 28.")
        self.neutral = set()
        wanted = ((line.fields.get("neutral") if line else "") or "").strip()
        if wanted:
            self.neutral = {i for i, n in self._names.items() if n.lower() == wanted.lower()}
            if not self.neutral:
                self.problems.append(f"The plan's `neutral: {wanted}` names a category Zenmoney does not have.")

    # ------------------------------------------------------------ flows

    def flows(self) -> list:
        """Money leaving the perimeter and money entering it.

        Each is (date, sign, rsd, eur, key, tx) with sign -1 for out and +1 for
        in. `key` is a tag id, NONE, or OUT. A move between two accounts of
        the perimeter is neither.

        A refund is on the spending side with its amounts negative, so every
        sum of spending nets it without knowing refunds exist.
        """
        if self._flows_cache is not None:
            return self._flows_cache
        P, F, out = self.perimeter, self.funded, []
        sent, bought = defaultdict(list), defaultdict(list)     # per funded account
        for t in self.tx:
            _, day, o, oa, oi, n, na, ni, tag, _, _ = t
            if o > 0 and oa in P and na in F and day >= F[na]:
                sent[na].append(t)              # counted below, as what it paid for
                continue
            if o > 0 and oa in F and na == oa and day >= F[oa]:
                bought[oa].append(t)
                continue
            if o > 0 and oa in P and na == oa and tag in self.neutral:
                # the other leg of a correction: less "other money in", not more spending
                out.append((day, 1, -self.to_rsd(o, oi, day), -self.to_eur(o, oi, day), tag, t))
            elif o > 0 and oa in P:
                if na == oa:
                    key = tag or NONE
                elif na in P:
                    key = None
                else:
                    key = self.counts_as.get(na, OUT)
                if key:
                    out.append((day, -1, self.to_rsd(o, oi, day), self.to_eur(o, oi, day), key, t))
            if n > 0 and na in P and (oa == na or oa not in P):
                key = (tag or NONE) if oa == na else OUT
                rsd, eur = self.to_rsd(n, ni, day), self.to_eur(n, ni, day)
                if key in self._spending_only:
                    out.append((day, -1, -rsd, -eur, key, t))
                else:
                    out.append((day, 1, rsd, eur, key, t))
        for acc in F:
            out += self._funded_flows(acc, sent[acc], bought[acc])
        self._flows_cache = out
        return out

    def _funded_flows(self, acc, sent: list, bought: list) -> list:
        """What the money sent to a funded account paid for.

        Each transfer pays for the oldest purchases on that account, from its
        first day, that no earlier transfer paid for: a purchase made before the
        money arrived counts too, which is how a reimbursement works. A covered
        purchase counts in its own category, on its own day, valued at the
        transfer's rate, so the euros counted are exactly the euros that left
        the budget. What a transfer has not paid for yet counts on its day as
        a transfer out of the budget (or the account's `counts:` category).
        """
        out, pool = [], [[t, t[5]] for t in sent]         # [transfer, roubles left in it]
        for p in bought:
            day, need, tag = p[1], p[2], p[8]
            while need > 1e-9 and pool:
                tr, left = pool[0]
                take = min(need, left)
                src = take / tr[5] * tr[2]                  # its value in what left the budget
                out.append((day, -1, self.to_rsd(src, tr[4], day), self.to_eur(src, tr[4], day), tag or NONE, p))
                need -= take
                pool[0][1] -= take
                if pool[0][1] <= 1e-9:
                    pool.pop(0)
        for tr, left in pool:
            src = left / tr[5] * tr[2]
            out.append((tr[1], -1, self.to_rsd(src, tr[4], tr[1]), self.to_eur(src, tr[4], tr[1]),
                        self.counts_as.get(acc, OUT), tr))
        return out

    def spent(self, tags, start: str, end: str) -> tuple:
        """(rsd, eur) leaving the perimeter in these categories, both dates inclusive."""
        r = e = 0.0
        for day, sign, rsd, eur, key, _ in self.flows():
            if sign < 0 and start <= day <= end and key in tags:
                r, e = r + rsd, e + eur
        return r, e

    # ------------------------------------------------------------ balances

    def balance(self, account: str, day: str) -> float:
        """An account's balance at the end of a day, walked back from today's."""
        b = self.accounts[account].get("balance") or 0
        own = self.accounts[account]["instrument"]
        for t in reversed(self.tx):
            if t[1] <= day:
                break
            if t[6] == account:
                b -= self._as(t[5], t[7], own, t[1])
            if t[3] == account:
                b += self._as(t[2], t[4], own, t[1])
        return b

    def _as(self, amount: float, instrument: int, own: int, day: str) -> float:
        """An amount in an account's own currency. Nearly always it already is.
        The exception is Zenmoney's Debts account: it is kept in one currency,
        and a loan in another is entered into it in that other one."""
        if instrument == own:
            return amount
        if own == self._eur:
            return self.to_eur(amount, instrument, day)
        rsd = self.to_rsd(amount, instrument, day)
        if own == self._rsd or own not in self.instruments:
            return rsd
        return rsd * self.instruments[self._rsd]["rate"] / self.instruments[own]["rate"]

    def _held(self, accounts, day: str) -> float:
        return sum(self.to_eur(self.balance(a, day), self.accounts[a]["instrument"], day) for a in accounts)

    def deposits(self, year: int) -> float:
        return sum(self.money_eur(l.amounts[0][0], l.amounts[0][1], f"{year}-01")
                   for l in self.plan.of("deposit", year) if l.amounts)

    def savings(self, day: str) -> float:
        """Saved at the end of a day: the savings accounts plus that year's deposits."""
        return self._held(self.savings_accounts, day) + self.deposits(int(day[:4]))

    def working(self, day: str) -> float:
        """Money in the perimeter that is not savings, in the savings currency."""
        return self._held(self.perimeter - self.savings_accounts, day)

    # ------------------------------------------------------------ the P&L

    def months_done(self, year: int) -> int:
        """Completed months of a year, as of today."""
        if year < self.today.year:
            return 12
        return 0 if year > self.today.year else self.today.month - 1

    def pnl(self, year: int) -> dict:
        """The P&L for a year: savings, income, monthly and annual lines, and what was unplanned."""
        lines = self._line_tags(year)
        start, end = f"{year}-01-01", f"{year}-12-31"
        asof = min(self.today.isoformat(), end)
        done = self.months_done(year)
        last_done = f"{year}-{done:02d}-{calendar.monthrange(year, done)[1]}" if done else None
        claimed = set()

        monthly = []
        for name in self.plan.names("monthly", year):
            tags = lines[("monthly", name)]
            claimed |= tags
            plan_year_eur = plan_now = 0.0
            for m in range(1, 13):
                amt = self.plan.monthly_amount(name, year, m)
                if amt:
                    plan_year_eur += self.money_eur(amt[0], amt[1], min(f"{year}-{m:02d}", asof[:7]))
            now = self.plan.monthly_amount(name, year, min(self.today.month, 12) if year == self.today.year else 12)
            if now:
                plan_now = self.money_rsd(now[0], now[1], asof[:7])
            rsd, eur = self.spent(tags, start, end)
            avg = self.spent(tags, start, last_done)[0] / done if done else None
            monthly.append({"name": name, "plan_month_rsd": plan_now, "avg_month_rsd": avg,
                            "plan_year_eur": plan_year_eur, "fact_rsd": rsd, "fact_eur": eur})

        annual = []
        for name in self.plan.names("annual", year):
            tags = lines[("annual", name)]
            claimed |= tags
            line = self.plan.of("annual", year)
            amt = next(l.amounts[0] for l in line if l.name == name)
            rsd, eur = self.spent(tags, start, end)
            annual.append({"name": name, "plan_eur": self.money_eur(amt[0], amt[1], asof[:7]),
                           "fact_rsd": rsd, "fact_eur": eur})

        other = defaultdict(lambda: [0.0, 0.0])
        for day, sign, rsd, eur, key, _ in self.flows():
            if sign < 0 and start <= day <= end and key not in claimed:
                other[key][0] += rsd
                other[key][1] += eur
        unplanned = sorted(({"name": self.name(k), "fact_rsd": v[0], "fact_eur": v[1]}
                            for k, v in other.items()), key=lambda r: -r["fact_eur"])

        # Each income line is its own schedule, counted against its own
        # payments. Read as one list, a second line's payments would use up
        # the first line's places, and a payment still to come would vanish.
        income_lines = []
        for l in self.plan.of("income", year):
            income_lines.append({"name": l.name, "tags": lines.get(("income", l.name), set()), "paid": 0, "fact": 0.0,
                                 "schedule": [self.money_eur(v, c, asof[:7]) for v, c in l.amounts]})
        income_tags = set().union(*[i["tags"] for i in income_lines]) if income_lines else set()
        income_fact = other_in = 0.0
        payments = 0
        for day, sign, rsd, eur, key, _ in self.flows():
            if sign > 0 and start <= day <= end:
                if key in income_tags:
                    income_fact += eur
                    payments += 1
                    line = next(i for i in income_lines if key in i["tags"])
                    line["paid"] += 1
                    line["fact"] += eur
                else:
                    other_in += eur
        schedule = [v for i in income_lines for v in i["schedule"]]
        income_left = sum(sum(i["schedule"][i["paid"]:]) for i in income_lines)
        payments_left = sum(max(len(i["schedule"]) - i["paid"], 0) for i in income_lines)

        target = sum(self.money_eur(l.amounts[0][0], l.amounts[0][1], asof[:7])
                     for l in self.plan.of("target", year) if l.amounts)
        opening = self.savings(f"{year - 1}-12-31") - self.deposits(year - 1) + self.deposits(year)
        closing = self.savings(asof)
        return {
            "year": year, "asof": asof, "months_done": done,
            "savings": closing, "savings_opening": opening, "saved": closing - opening, "target": target,
            "income_plan": sum(schedule), "income_fact": income_fact, "income_payments": payments,
            "income_schedule": schedule, "other_inflows": other_in,
            "income_left": income_left, "payments_left": payments_left,
            "monthly": monthly, "annual": annual, "unplanned": unplanned,
            "annual_tags": set().union(*[t for (k, _), t in lines.items() if k == "annual"]) if lines else set(),
        }

    # ------------------------------------------------------------ forward

    def on_hand(self, day: str) -> float:
        """Money on hand: the budget's accounts that are neither savings nor
        money lent (Debts), in the savings currency."""
        return self._held(self.perimeter - self.savings_accounts - self.debt_accounts, day)

    def owed_by(self, payee: str) -> float:
        """What a person owes, in the savings currency, by the debt accounts: every move into
        one with them as payee, less every move out with them as payee."""
        total = 0.0
        for t in self.tx:
            _, day, o, oa, oi, n, na, ni, _, who, _ = t
            if (who or "").strip().lower() != payee.strip().lower():
                continue
            # by the debt side, as `debts` counts: a repayment in another currency closes the loan
            if na in self.debt_accounts and oa not in self.debt_accounts:
                total += self.to_eur(n, ni, day)
            elif oa in self.debt_accounts and na not in self.debt_accounts:
                total -= self.to_eur(o, oi, day)
        return total

    def debts(self) -> list:
        """[(who, {currency: amount}, last day)] by every debt account, all years —
        the app's Debts screen. A move into a debt account with them as payee is a
        loan (they owe us: positive), a move out is a repayment or our borrowing.
        People are told apart by the payee, case aside; a settled one has {}."""
        debt = {i for i, a in self.accounts.items() if a.get("type") == "debt"}
        people: dict[str, dict] = {}
        for t in self.tx:
            _, day, o, oa, oi, n, na, ni, _, who, _ = t
            if (na in debt) == (oa in debt):
                continue
            name = (who or "").strip()
            p = people.setdefault(name.lower(), {"name": name or "(no one named)", "owed": {}, "last": day})
            # Counted by its debt side, the currency the debt is owed in, so a debt
            # lent in one currency and repaid in another (onto a card in that
            # currency) closes instead of showing as owed and overpaid at once.
            cur, amount = (self._currency.get(ni, "?"), n) if na in debt else (self._currency.get(oi, "?"), -o)
            p["owed"][cur] = p["owed"].get(cur, 0.0) + amount
            p["last"] = max(p["last"], day)
        return [(p["name"], {c: v for c, v in p["owed"].items() if abs(v) >= 0.005}, p["last"])
                for p in people.values()]

    def receivables(self, year: int) -> list:
        """[(name, eur)] of the loans expected back by the end of `year`: each
        `receivable` line counts what its payee still owes by the debt accounts,
        never more than the line's amount, so another loan to the same person
        is not swept in, and a repayment lowers it on its own."""
        out = []
        for l in self.plan.of("receivable", year):
            if l.fields["by"] > f"{year}-12-31":
                continue
            owed = max(self.owed_by(l.fields["payee"]), 0.0)
            cap = sum(self.money_eur(v, c, self.today.isoformat()[:7]) for v, c in l.amounts) if l.amounts else owed
            if min(owed, cap) >= 1:
                out.append((l.name, min(owed, cap)))
        return out

    def budget_month_start(self, d: date) -> date:
        """The first day of the budget month a day falls in (`month_start`)."""
        ms = self.month_start
        if d.day >= ms:
            return d.replace(day=ms)
        return (d.replace(day=1) - timedelta(days=1)).replace(day=ms)

    def _next_budget_month(self, s: date) -> date:
        return (s.replace(day=28) + timedelta(days=4)).replace(day=self.month_start)

    def monthly_to_come(self, year: int) -> list:
        """[(name, eur)]: each monthly line still to be paid for, by budget
        month (`month_start` to the day before the next one).

        **A budget month is counted whole**, including the one that runs past
        31 December: the salary that opens a budget month pays for all of it,
        so that money is spoken for before any of it can be saved. Counting
        only the days up to 31 December makes the year end look better than it
        is. Every budget month beginning on or before 31 December counts; the
        one under way counts what is left of its lines after what has been
        spent in it, never below zero. Which line applies is the plan's for the
        month the budget month starts in."""
        lines = self._line_tags(year)
        today, end = self.today, date(year, 12, 31)
        out = []
        for name in self.plan.names("monthly", year):
            tags, left = lines[("monthly", name)], 0.0
            s = self.budget_month_start(today)
            while s <= end:
                amt = self.plan.monthly_amount(name, s.year, s.month) if s.year == year else None
                if amt:
                    eur = self.money_eur(amt[0], amt[1], s.isoformat()[:7])
                    if s <= today:
                        eur = max(eur - self.spent(tags, s.isoformat(), today.isoformat())[1], 0)
                    left += eur
                s = self._next_budget_month(s)
            if left >= 1:
                out.append((name, left))
        return out

    def budget_horizon(self, year: int) -> date:
        """The last day the forecast pays for: the end of the last budget month
        that begins on or before 31 December (7 January for `month_start: 8`)."""
        s = self.budget_month_start(self.today)
        end = date(year, 12, 31)
        while self._next_budget_month(s) <= end:
            s = self._next_budget_month(s)
        return self._next_budget_month(s) - timedelta(days=1)

    def forecast(self) -> dict:
        """Savings by 31 December if the plan holds.

            saved so far (the savings accounts, against 1 January)
          + loans expected back by 31 Dec (`receivable` lines)
          + income still to come, line by line
          − the plan still to pay for: the monthly lines of every budget month
            that starts by 31 Dec, whole, plus what is left of the annual lines
          + the money on hand in the other accounts, which pays for that plan,
            but only as far as it goes

        **Savings are the savings accounts, and nothing else.** Money in the
        spending accounts is set aside to be spent: it pays for the plan before
        any savings are touched, and what is left of it on 31 December is not
        counted as saved.

        One forecast, computed here, which every AI quotes; money lent is
        outside it unless a line says it is expected back. The last three
        months' average is worked out too, as `pace_projected`, on the same
        basis and over the same stretch, and is shown beneath, never as the
        forecast.
        """
        today, year = self.today, self.today.year
        p = self.pnl(year)
        asof = today.isoformat()

        first = today.replace(day=1)
        window_end = first - timedelta(days=1)
        window_start = _add_months(first.isoformat()[:7], -3) + "-01"
        everyday = sum(eur for day, sign, _, eur, key, _ in self.flows()
                       if sign < 0 and window_start <= day <= window_end.isoformat()
                       and key not in p["annual_tags"])
        rate = everyday / 3
        # The pace is a monthly average, so its stretch is measured in average
        # months, and it is the stretch the plan is counted over: otherwise the
        # two numbers under each other would not be comparable.
        horizon = self.budget_horizon(year)
        months_left = max((horizon - today).days + 1, 0) / 30.44

        annual_left = [(a["name"], max(a["plan_eur"] - a["fact_eur"], 0)) for a in p["annual"]]
        annual_left = [(n, v) for n, v in annual_left if v >= 1]
        on_hand = self.on_hand(asof)
        receivable = self.receivables(year)
        monthly_left = self.monthly_to_come(year)
        planned = sum(v for _, v in monthly_left)

        spend_left = planned + sum(v for _, v in annual_left)
        pace_spend = rate * months_left

        base = p["saved"] + sum(v for _, v in receivable) + p["income_left"]
        return {
            "year": year, "target": p["target"], "saved": p["saved"], "savings": p["savings"],
            "on_hand": on_hand, "receivable": receivable,
            "income_left": p["income_left"], "payments_left": p["payments_left"],
            "monthly_left": planned, "monthly_left_lines": monthly_left,
            "run_rate": rate, "run_window": (window_start[:7], window_end.isoformat()[:7]),
            "months_left": months_left, "annual_left": annual_left,
            "horizon": horizon.isoformat(),
            "spend_left": spend_left, "covered": min(on_hand, spend_left),
            "projected": base - spend_left + min(on_hand, spend_left),
            "pace_projected": base - pace_spend + min(on_hand, pace_spend),
        }

    # ------------------------------------------------------------ drill-down

    def by_month(self, tags, year: int) -> list:
        """[(month, rsd, eur)] for a set of categories in a year."""
        out = defaultdict(lambda: [0.0, 0.0])
        for day, sign, rsd, eur, key, _ in self.flows():
            if sign < 0 and day[:4] == str(year) and key in tags:
                out[day[:7]][0] += rsd
                out[day[:7]][1] += eur
        return [(f"{year}-{m:02d}", *out.get(f"{year}-{m:02d}", (0.0, 0.0))) for m in range(1, 13)]

    def transactions(self, start: str, end: str, tags=None, account=None, words=()) -> list:
        """Rows of the ledger itself, newest first. Not limited to the perimeter:
        this is the view for looking something up."""
        out = []
        for t in reversed(self.tx):
            if not (start <= t[1] <= end):
                continue
            if tags is not None and (t[8] or NONE) not in tags:
                continue
            if account and account not in (t[3], t[6]):
                continue
            text = f"{t[9] or ''} {t[10] or ''}".lower()
            if any(w not in text for w in words):
                continue
            out.append(t)
        return out

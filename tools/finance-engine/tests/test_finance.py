"""The finance numbers on a ledger small enough to check by hand. No network."""
import datetime, sys, tempfile, time
from pathlib import Path

root = Path(tempfile.mkdtemp(prefix="finance-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from finance import config
config.PLAN_FILE = root / "plan.md"
config.FINANCE_DB = root / "finance.db"
config.ZENMONEY_TOKEN = None
config.LOCAL, config.SAVINGS = "RSD", "EUR"
config.local_now = lambda: datetime.datetime(2026, 10, 10, 12, 0)
cfg = config
from finance import mirror, plan as plan_file, numbers, report

ok = fails = 0
def check(name, cond, detail=""):
    global ok, fails
    ok, fails = ok + bool(cond), fails + (not cond)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"\n      {str(detail)[:900]}"))

EUR, RSD = 3, 12229
def acc(id, title, ins, bal, savings=False):
    return dict(id=id, title=title, instrument=ins, balance=bal, archive=False, inBalance=True, savings=savings)
def tag(id, title, parent=None, income=False):
    return dict(id=id, title=title, parent=parent, showIncome=income, showOutcome=not income)
n = 0
def tx(day, out=0, oa=None, inc=0, ia=None, tags=None, payee=None, deleted=False):
    global n
    n += 1
    cur = lambda a: EUR if a == "eur" else RSD
    return dict(id=f"t{n}", date=day, deleted=deleted, hold=None, created=n, changed=n,
                outcome=out, outcomeAccount=oa or ia, outcomeInstrument=cur(oa or ia),
                income=inc, incomeAccount=ia or oa, incomeInstrument=cur(ia or oa),
                tag=tags, payee=payee, comment=None)

answer = {
    "serverTimestamp": 100,
    "instrument": [dict(id=EUR, shortTitle="EUR", rate=90.0), dict(id=RSD, shortTitle="RSD", rate=0.75)],
    "account": [acc("eur", "EUR Bank", EUR, 3000, savings=True), acc("rsd", "RSD Bank", RSD, 20000),
                acc("hers", "Her cash ", RSD, 0), acc("other", "Elsewhere", RSD, 0)],
    "tag": [tag("food", "Groceries", "flex"), tag("flex", "Flexible"), tag("pay", "Salary", income=True),
            tag("trip", "Travel"), tag("tix", "Tickets", "trip"), tag("hers", "Partner"),
            tag("odd", "Odd"), dict(id="swap", title="Swap", parent=None, showIncome=True, showOutcome=True)],
    "transaction": [
        tx("2025-12-20", inc=1000, ia="eur", tags=["pay"]),
        tx("2026-01-05", inc=1000, ia="eur", tags=["pay"]),
        tx("2026-01-06", out=500, oa="eur", inc=60000, ia="rsd"),          # converted at 120
        tx("2026-01-10", out=24000, oa="rsd", tags=["food"], payee="Maxi"),
        tx("2026-07-10", out=12000, oa="rsd", tags=["food"], payee="Maxi"),
        tx("2026-08-10", out=12000, oa="rsd", tags=["food"], payee="Quick Duck"),
        tx("2026-09-10", out=12000, oa="rsd", tags=["food"], payee="Maxi"),
        tx("2026-02-01", out=6000, oa="rsd", tags=["tix"]),
        tx("2026-03-01", out=1200, oa="rsd", inc=1200, ia="hers"),           # cash handed to her
        tx("2026-03-02", out=2400, oa="rsd", inc=2400, ia="other"),          # left the budget
        tx("2026-04-01", out=3600, oa="rsd", tags=["odd"]),                  # no plan line
        tx("2026-04-02", out=9999, oa="rsd", tags=["food"], deleted=True),
        tx("2026-05-01", out=8000, oa="rsd", tags=["odd"]),                  # bought, and
        tx("2026-06-01", inc=5000, ia="rsd", tags=["odd"]),                  # mostly refunded later
        tx("2026-06-10", out=1100, oa="other", inc=1100, ia="rsd"),          # a refund that arrived as a transfer,
        tx("2026-06-10", inc=1100, ia="rsd", tags=["tix"]),                  # said to be one by a pair:
        tx("2026-06-10", out=1100, oa="rsd", tags=["swap"]),                 # the refund, and its neutral leg
    ],
}
conn = mirror.connect()
mirror.apply(conn, answer)
mirror._set_state(conn, "synced_at", int(time.time()))
conn.commit()

PLAN = """# Plan

# Lines

## Accounts in the budget
kind: perimeter
accounts: EUR Bank, RSD Bank
counts: Her cash = Partner
neutral: Swap

## 2026 · Savings
kind: target
amount: 2 000 EUR

## 2026 · Salary
kind: income
amount: 1000 EUR x12

## 2026 · Flexible / Groceries
kind: monthly
amount: 10000 RSD

## 2026 · Flexible / Groceries
kind: monthly
amount: 15000 RSD
from: 2026-07

## 2026 · Travel
kind: annual
amount: 100 EUR

## 2026 · Deposit
kind: deposit
amount: 400 EUR

## 2026 · Ghost
kind: monthly
amount: 1 RSD

## 2026 · Broken
kind: monthly
amount: lots
"""
config.PLAN_FILE.write_text(PLAN, encoding="utf-8")
p = plan_file.load()
check("an amount that cannot be read is reported, and the line is not used",
      len(p.problems) == 1 and "Broken" in p.problems[0] and not any(l.name == "Broken" for l in p.lines), p.problems)
check("a monthly line changes from the month it says",
      p.monthly_amount("Flexible / Groceries", 2026, 6) == (10000, "RSD")
      and p.monthly_amount("Flexible / Groceries", 2026, 7) == (15000, "RSD"))
check("an income schedule is one amount per payment", len(p.of("income", 2026)[0].amounts) == 12)
check("spaces in a number are read", p.of("target", 2026)[0].amounts == [(2000.0, "EUR")])

b = numbers.Book(conn, p, datetime.date(2026, 10, 10))
check("the rate is what was converted at",
      b.rate("2026-01") == 120 and b.rate("2026-09") == 120 and b.rate("2025-12") == 120)
check("a parent's name covers its children", b.resolve("Travel") == {"trip", "tix"})
check("a full name is that category", b.resolve("Flexible / Groceries") == {"food"})
check("a balance is walked back from today's",
      b.balance("eur", "2025-12-31") == 2500 and b.balance("rsd", "2026-01-09") == 95100,
      (b.balance("eur", "2025-12-31"), b.balance("rsd", "2026-01-09")))
check("a deleted transaction is not counted", b.spent({"food"}, "2026-01-01", "2026-12-31")[0] == 60000)
r = b.pnl(2026)
check("saved is savings now less savings at the start of the year", r["savings"] == 3400 and r["saved"] == 500,
      (r["savings"], r["saved"]))
check("income is the income category, counted in payments", r["income_fact"] == 1000 and r["income_payments"] == 1)
names = {u["name"]: round(u["fact_rsd"]) for u in r["unplanned"]}
check("a transfer out of the budget is spending, and a category with no line is shown",
      names == {numbers.OUT: 2400, "Odd": 6600, "Partner": 1200}, names)
check("a refund comes off the category, in the month it arrived, and the purchase stays",
      [round(r) for _, r, _ in b.by_month({"odd"}, 2026)][3:6] == [3600, 8000, -5000], b.by_month({"odd"}, 2026))
check("a refund is not income, and not other money in", r["income_fact"] == 1000 and r["other_inflows"] == 0,
      (r["income_fact"], r["other_inflows"]))
trip = next(a for a in r["annual"] if a["name"] == "Travel")
check("a transfer in, re-labelled as a refund by a neutral pair, comes off the category and is not counted twice",
      round(trip["fact_rsd"]) == 6000 - 1100 and abs(r["other_inflows"]) < 1e-6 and "Swap" not in names,
      (trip["fact_rsd"], r["other_inflows"], names))
check("a move between two budget accounts is neither", not any(f[5][2] == 500 for f in b.flows()))
check("a plan line that matches nothing is reported", any("Ghost" in x for x in b.problems), b.problems)
food = next(m for m in r["monthly"] if "Groceries" in m["name"])
check("the monthly average is over completed months", round(food["avg_month_rsd"]) == round(60000 / 9), food)
f = b.forecast()
check("the everyday rate is the last three completed months",
      round(f["run_rate"]) == 100 and f["run_window"] == ("2026-07", "2026-09"), f)
check("income still to come is the schedule after the payments received",
      f["income_left"] == 11000 and f["payments_left"] == 11)
check("an annual line contributes what is left of it", [(n, round(v, 2)) for n, v in f["annual_left"]] == [("Travel", 59.17)], f["annual_left"])
food_left = 3 * b.money_eur(15000, "RSD", "2026-10")          # October (nothing spent yet), November, December
check("monthly spending to come is the plan's lines in force, not the average",
      [n for n, _ in f["monthly_left_lines"]] == ["Flexible / Groceries"] and abs(f["monthly_left"] - food_left) < 1e-6,
      f["monthly_left_lines"])
spend = f["monthly_left"] + (100 - 4900 / 120)
expect = f["saved"] + 11000 - spend + min(f["on_hand"], spend)
check("the projection is the sum of its parts", abs(f["projected"] - expect) < 1e-6, (f["projected"], expect))
paced = f["run_rate"] * f["months_left"]
pace = f["saved"] + 11000 - paced + min(f["on_hand"], paced)
check("the recent pace is worked out beside it, not instead, and over the same stretch",
      abs(f["pace_projected"] - pace) < 1e-6 and f["horizon"] == b.budget_horizon(2026).isoformat(),
      (f["pace_projected"], pace, f["horizon"]))

s = report.view("status")
check("status says where the year ends and against what", "Projected saved by 31 Dec 2026" in s and "2,000" in s, s)
w = report.whatif("12000 RSD", "a phone")
check("a purchase is subtracted in euros", "a phone (12,000 RSD)" in w and "Without it" in w, w)
check("an amount with no currency is refused, with the shape", report.whatif("1000").startswith("NOT DONE"))
c = report.view("category", category="nothing like this")
check("an unknown category lists the categories", "Flexible / Groceries" in c and "No category matches" in c, c)
t = report.view("transactions", period="2026", query="maxi")
check("transactions are found by a word in the merchant, with a total",
      "3 transactions" in t and "Quick Duck" not in t, t)
check("a view that does not exist names the ones that do", "status · pnl" in report.view("nope"))

# --- a balance walked back through an entry in another currency (Zenmoney's Debts account:
#     kept in dinars, and a loan of 10 euros is entered into it as 10 EUR)
b2 = numbers.Book(conn, plan_file.load(), cfg.local_now().date())
b2.accounts["debts"] = dict(id="debts", title="Debts", instrument=RSD, balance=1200.0, archive=False)
b2.tx = list(b2.tx) + [("loan", "2026-09-15", 10, "eur", EUR, 10, "debts", EUR, None, "Friend", None)]
check("a balance is walked back in the account's own currency, whatever the entry was in",
      b2.balance("debts", "2026-09-14") == 0 and b2.balance("debts", "2026-09-15") == 1200,
      (b2.balance("debts", "2026-09-14"), b2.rate("2026-09")))

# --- debts: who owes what, across all years, per person
b2.accounts["debts"]["type"] = "debt"
b2.tx = list(b2.tx) + [
    ("l1", "2025-11-15", 20000, "rsd", RSD, 20000, "debts", RSD, None, "Alex Smith", None),
    ("r1", "2026-11-30", 10000, "debts", RSD, 10000, "rsd", RSD, None, "Alex Smith", None),
    ("l2", "2024-01-01", 750, "rsd", RSD, 750, "debts", RSD, None, "Sam", None),
    ("r2", "2024-02-01", 750, "debts", RSD, 750, "rsd", RSD, None, "sam ", None),
    ("b1", "2026-01-03", 3000, "debts", RSD, 3000, "rsd", RSD, None, "Kim", None),
]
d = {r[0]: r for r in b2.debts()}
check("a debt is counted across years: 20,000 lent in 2025, 10,000 back in 2026",
      d["Alex Smith"][1] == {"RSD": 10000}, d.get("Alex Smith"))
check("a repaid loan is settled whatever the case of the name", d["Sam"][1] == {}, d.get("Sam"))
check("money borrowed is negative: we owe", d["Kim"][1] == {"RSD": -3000}, d.get("Kim"))
check("a 10 EUR loan stays in euros", d["Friend"][1] == {"EUR": 10}, d.get("Friend"))
b2.tx = list(b2.tx) + [
    ("e1", "2026-12-14", 6220, "rsd", RSD, 6220, "debts", RSD, None, "Lee", None),
    ("e2", "2026-12-14", 6220, "debts", RSD, 55.0, "eur", EUR, None, "Lee", None),
]
d = {r[0]: r for r in b2.debts()}
check("a debt repaid in another currency is settled: the transfer's debt side closes it",
      d["Lee"][1] == {}, d.get("Lee"))
check("and nothing of it is still expected back", abs(b2.owed_by("Lee")) < 0.01, b2.owed_by("Lee"))
check("the debts view answers on a ledger with no debt account", "Nothing in Debts" in report.view("debts"))

text, said = plan_file.with_amount(PLAN, "monthly", "Flexible / Groceries", 2026, "20000 rsd", "2026-10")
p2 = plan_file.parse(text)
check("a monthly budget changed mid-year is a new line from that month; earlier months keep theirs",
      len(p2.problems) == len(plan_file.parse(PLAN).problems) and p2.monthly_amount("Flexible / Groceries", 2026, 9) == (15000, "RSD")
      and p2.monthly_amount("Flexible / Groceries", 2026, 10) == (20000, "RSD") and "from 2026-10" in said, said)
text2, said = plan_file.with_amount(text, "monthly", "Flexible / Groceries", 2026, "21000 RSD", "2026-10")
check("changed again in the same month, that line is rewritten, not stacked",
      text2.count("## 2026 · Flexible / Groceries") == 3
      and plan_file.parse(text2).monthly_amount("Flexible / Groceries", 2026, 10) == (21000, "RSD"), text2)
text3, said = plan_file.with_amount(PLAN, "annual", "Travel", 2026, "250 EUR")
check("an annual line is rewritten for the year, and nothing else in the file moves",
      "amount: 250 EUR" in text3 and text3.replace("amount: 250 EUR", "amount: 100 EUR") == PLAN, said)
try:
    plan_file.with_amount(PLAN, "annual", "Travel", 2026, "lots")
    refused = False
except ValueError as e:
    refused = "not an amount" in str(e)
check("an amount that cannot be read is refused in words, and the file is not touched", refused)

# ---------------------------------------------------------------- Zenmoney's own budgets
from finance import budgets
D = datetime.date
check("a budget month can start on salary day: the 3rd of November is still October",
      budgets.current_month(D(2026, 11, 3), 8) == "2026-10" and budgets.current_month(D(2026, 10, 8), 8) == "2026-10"
      and budgets.current_month(D(2026, 1, 5), 8) == "2025-12" and budgets.current_month(D(2026, 10, 11), 1) == "2026-10")
cmp_ = budgets.compare(b, [], "2026-10")
check("a monthly line that is one category can be mirrored, with the plan's amount for that month",
      cmp_ and all(d["zen"] == 0 and d["row"] is None for d in cmp_)
      and {d["name"] for d in cmp_} <= set(b.plan.names("monthly", 2026)), cmp_)
one = cmp_[0]
again = budgets.compare(b, [{"date": "2026-10-01", "tag": one["tag"], "outcome": one["plan"]},
                            {"date": "2026-09-01", "tag": one["tag"], "outcome": 1}], "2026-10")
check("a row of the same month and amount is no difference; another month's row is not looked at",
      next(d for d in again if d["name"] == one["name"])["zen"] == one["plan"], again)

# ---------------------------------------------------------------- what a project cost
from finance import budget

NOTES = """## The trip

Prose, with a link.

## Budget

| Item | Date | Category | Plan | Status | Note |
|------|------|----------|------|--------|------|
| Flights x2 | 2026-02-01 | Travel / Tickets | 60 EUR | paid | airline |
| Yacht | 2026-11-01..2026-11-07 | Travel / Lodging | 12 000 RSD | part | |
| Hotel, 1 night | 2026-11-07 | Travel / Lodging | ~50 EUR | open | |
| Spending on the trip | | | 1,000 EUR | | |

## Gear

- a jacket
"""
bp = budget.parse(NOTES)
check("the Budget table is read: four rows, money in two currencies, a span of days, a default status",
      bp.present and not bp.problems and [r.item for r in bp.rows] ==
      ["Flights x2", "Yacht", "Hotel, 1 night", "Spending on the trip"]
      and bp.rows[1].plan == (12000.0, "RSD") and bp.rows[1].until == "2026-11-07"
      and bp.rows[2].plan == (50.0, "EUR") and bp.rows[3].plan == (1000.0, "EUR")
      and bp.rows[3].status == "open", (bp.problems, bp.rows))
check("notes with no Budget section have no plan and nothing wrong",
      not budget.parse("## The trip\n\nNothing yet.").present and budget.check("## x\n\n- y") == [])
bad = budget.check("## Budget\n\n| Item | Plan | Status |\n|---|---|---|\n| A | lots | paid |\n| A | 5 EUR | maybe |\n|  | 3 EUR | |\n")
check("a Budget table that would not read is refused with each reason",
      any("'lots'" in p for p in bad) and any("Two Budget rows are called 'A'" in p for p in bad)
      and any("'maybe'" in p for p in bad) and any("has no Item" in p for p in bad), bad)
check("a column the table does not have is refused",
      any("'cost'" in p for p in budget.check("## Budget\n\n| Item | Cost |\n|---|---|\n| A | 5 EUR |\n")))
check("an agent's 'hotel' finds the row 'Hotel, 1 night'; a word in two rows finds neither",
      budget.match_item(bp.rows, "hotel")[0].item == "Hotel, 1 night"
      and budget.match_item(bp.rows, "yacht")[0].item == "Yacht"
      and budget.match_item(bp.rows, "o")[0] is None)

# t8: 6,000 RSD tickets (50 EUR at 120); t14: 5,000 RSD refunded; t9: 1,200 RSD moved to her cash
paid = [("t8", "Flights x2"), ("t9", None), ("t14", "Gone row"), ("t999", "Yacht")]
r = budget.compute(bp, paid, b, "2026-10-10")
rows = {x["item"]: x for x in r["rows"]}
check("a payment attached to a row is that row's fact, in euros at its month's rate",
      round(rows["Flights x2"]["fact"], 2) == 50.0 and rows["Flights x2"]["payments"][0]["id"] == "t8",
      rows["Flights x2"])
check("a paid row has nothing left; an open one has its plan less what is attached",
      rows["Flights x2"]["left"] == 0 and rows["Hotel, 1 night"]["left"] == 50
      and round(rows["Yacht"]["plan"]) == 100 and rows["Yacht"]["left"] == rows["Yacht"]["plan"])
check("a payment with no row, or a row that is gone, is 'not in the plan'; a refund counts negative; "
      "a move to another account counts what left",
      sorted(p["id"] for p in r["unplanned"]) == ["t14", "t9"]
      and round(sum(p["eur"] for p in r["unplanned"]), 2) == round(10 - 5000 / 120, 2)
      and next(p for p in r["unplanned"] if p["id"] == "t14")["was"] == "Gone row", r["unplanned"])
check("a payment deleted in Zenmoney is named, not counted", [m["id"] for m in r["missing"]] == ["t999"])
check("the totals add up: expected is spent plus what is left to pay",
      round(r["expected"], 2) == round(r["fact"] + r["left"], 2)
      and round(r["plan"], 2) == round(60 + 100 + 50 + 1000, 2), (r["plan"], r["fact"], r["left"]))
txt = "\n".join(budget.render(r))
check("the text for a model names the totals, the rows, the payments and what is wrong",
      "Budget, in EUR — plan 1,210" in txt and "#t8" in txt and "Not in the plan: 2 payments" in txt
      and "no longer in Zenmoney" in txt and "Hotel, 1 night · 2026-11-07 · open" in txt, txt)
check("a project with neither a plan nor a payment shows nothing",
      budget.render(budget.compute(budget.parse(""), [], b, "2026-10-10")) == [])

mirror._set_state(conn, "synced_at", int(time.time()) - 3 * 3600)
conn.commit()
s = report.view("status")
check("with Zenmoney unreachable it answers from the copy and says how old it is",
      s.startswith("[These numbers are 3 hours old") and "Projected" in s, s[:300])

from types import SimpleNamespace
named = SimpleNamespace(accounts={"a": {"title": "Cash"}, "b": {"title": "Cash (partner)"}, "c": {"title": "Main card"}})
check("an exact account name wins over a longer one that contains it", report._account_hits(named, " cash ") == ["a"])
check("a part of a name still finds every account it is in", report._account_hits(named, "partner") == ["b"]
      and report._account_hits(named, "ca") == ["a", "b", "c"] and report._account_hits(named, "") == [])

print(f"\n{ok} passed, {fails} failed")
sys.exit(1 if fails else 0)

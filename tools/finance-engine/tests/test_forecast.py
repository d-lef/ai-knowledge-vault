"""The year-end forecast and Zenmoney's budgets, on a ledger small enough to
check by hand. No network.

The rules, each a check below:
  - savings are the accounts the plan names (the euro accounts), nothing else;
  - money on hand in the other accounts is not savings: it pays for the plan,
    and what is left of it on 31 December is not saved;
  - a loan counts only through a `receivable` line, and only what is still owed;
  - every income line is its own schedule;
  - monthly spending to come is by budget month (8th to 7th), each counted
    whole: a salary pays for its whole budget month, the January days included;
  - the pace is shown beside, never as the forecast;
  - the app's budget is written so the app's "left" is the budget's "left".
"""
import datetime, sys, tempfile, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")   # the minus sign in names breaks a Windows console

root = Path(tempfile.mkdtemp(prefix="forecast-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from finance import config
config.PLAN_FILE = root / "plan.md"
config.FINANCE_DB = root / "finance.db"
config.ZENMONEY_TOKEN = None
config.LOCAL, config.SAVINGS = "RSD", "EUR"
config.local_now = lambda: datetime.datetime(2026, 11, 29, 12, 0)
cfg = config
from finance import mirror, plan as plan_file, numbers, report, budgets

ok = fails = 0
def check(name, cond, detail=""):
    global ok, fails
    ok, fails = ok + bool(cond), fails + (not cond)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"\n      {str(detail)[:900]}"))

EUR, RSD, RUB = 3, 12229, 2
CUR = {"eur": EUR, "usd": EUR, "rsd": RSD, "rub": RUB, "debts": RSD, "card": RUB}
def acc(id, title, ins, bal, savings=False, kind="ccard", in_balance=True):
    return dict(id=id, title=title, instrument=ins, balance=bal, archive=False, inBalance=in_balance,
                savings=savings, type=kind)
def tag(id, title, income=False, parent=None):
    return dict(id=id, title=title, parent=parent, showIncome=income, showOutcome=not income)
n = 0
def tx(day, out=0, oa=None, inc=0, ia=None, tags=None, payee=None, oi=None, ii=None):
    global n
    n += 1
    return dict(id=f"t{n}", date=day, deleted=False, hold=None, created=n, changed=n,
                outcome=out, outcomeAccount=oa or ia, outcomeInstrument=oi or CUR[oa or ia],
                income=inc, incomeAccount=ia or oa, incomeInstrument=ii or CUR[ia or oa],
                tag=tags, payee=payee, comment=None)

txs = [tx("2026-01-02", out=100, oa="eur", inc=11700, ia="rsd")]                         # 117 a euro
txs += [tx(f"2026-{m:02d}-05", inc=1000, ia="eur", tags=["pay"]) for m in range(1, 12)]   # 11 salaries
txs += [tx(f"2026-{m:02d}-11", inc=10000, ia="rub", tags=["rent"]) for m in range(10, 12)]  # 2 rents so far
txs += [tx(f"2026-{m:02d}-15", out=30000, oa="rsd", tags=["cafe"]) for m in range(8, 11)]  # Aug-Oct pace
txs += [tx("2026-11-03", out=11700, oa="rsd", tags=["cafe"]),                             # before the budget month
        tx("2026-11-10", out=5850, oa="rsd", tags=["cafe"]),                              # in it: 50 EUR
        tx("2026-11-12", out=3000, oa="card", tags=["cafe"])]                             # her card: the app sees it
txs += [tx("2026-08-29", out=250, oa="eur", inc=29250, ia="debts", payee="Alex"),         # a loan: 250 EUR
        tx("2026-10-17", out=11700, oa="rsd", inc=11700, ia="debts", payee="Alex"),       # and 100 EUR more
        tx("2026-11-20", out=5850, oa="debts", inc=5850, ia="rsd", payee="Alex"),         # 50 EUR repaid
        tx("2026-03-01", out=23400, oa="rsd", inc=23400, ia="debts", payee="Sam")]       # an old loan, no line
answer = {
    "serverTimestamp": 100,
    "instrument": [dict(id=EUR, shortTitle="EUR", rate=117.0), dict(id=RSD, shortTitle="RSD", rate=1.0),
                   dict(id=RUB, shortTitle="RUB", rate=1.3)],
    "account": [acc("eur", "EUR Bank", EUR, 5000, savings=True), acc("usd", "USD Cash", EUR, 0, savings=True),
                acc("rsd", "RSD Bank", RSD, 58500), acc("rub", "RUB Card", RUB, 900, in_balance=False),
                acc("debts", "Debts", RSD, 64350, kind="debt", in_balance=False),
                acc("card", "Her card", RUB, 0)],
    "tag": [tag("pay", "Salary", True), tag("rent", "Rent in", True), tag("cafe", "Cafes"),
            tag("bills", "Bills"), tag("flat", "Rent", parent="bills")],
    "transaction": txs,
}
conn = mirror.connect()
mirror.apply(conn, answer)
mirror._set_state(conn, "synced_at", int(time.time()))
conn.commit()

PLAN = """# Plan

## Accounts in the budget
kind: perimeter
accounts: EUR Bank, USD Cash, RSD Bank, RUB Card, Debts
savings: EUR Bank
month_start: 8

## 2026 · Savings
kind: target
amount: 7000 EUR

## 2026 · Salary
kind: income
amount: 1000 EUR x12

## 2026 · Rent in
kind: income
amount: 10000 RUB x3

## 2026 · Debt / Alex, loan
kind: receivable
amount: 250 EUR, 11700 RSD
payee: Alex
by: 2026-12-31

## 2026 · Cafes
kind: monthly
amount: 23400 RSD

## 2026 · Cafes
kind: monthly
amount: 15500 RSD
from: 2026-12

## 2026 · Bills / Rent
kind: monthly
amount: 46800 RSD
"""
config.PLAN_FILE.write_text(PLAN, encoding="utf-8")
b = numbers.Book(conn, plan_file.load(), datetime.date(2026, 11, 29))
check("the plan reads with no problems", not b.problems and not b.plan.problems, (b.problems, b.plan.problems))
f = b.forecast()
E = lambda rsd: rsd / 117.0

check("savings are only the accounts the plan names (USD Cash off)", [b.account_title(a) for a in b.savings_accounts] == ["EUR Bank"])
check("on hand is today's dinars and roubles, not Debts and not the change since 1 January",
      abs(f["on_hand"] - (E(58500) + 900 * 1.3 / 117.0)) < 1e-6, f["on_hand"])
check("a loan counts what is still owed (250 + 100 − 50 EUR), the old loan with no line does not",
      [(nm, round(v, 2)) for nm, v in f["receivable"]] == [("Debt / Alex, loan", 300.0)], f["receivable"])
check("each income line keeps its own place: one salary and one rent to come",
      f["payments_left"] == 2 and abs(f["income_left"] - (1000 + 10000 * 1.3 / 117.0)) < 1e-6, f["income_left"])

ml = dict(f["monthly_left"] and f["monthly_left_lines"])
# Budget month 8 Nov – 7 Dec: cafés 200 EUR line, 50 EUR spent since the 8th on the RSD account (the card is
# outside the budget) -> 150. Then 8 Dec – 7 Jan, whole: cafés 15,500 RSD and the bills line, nothing
# spent in it yet.
cafe = (200 - 50) + E(15500)
check("a budget month is counted whole, the one under way less what it has spent",
      abs(ml["Cafes"] - cafe) < 1e-6, (ml, cafe))
check("every line counts in both budget months, bills and flexible alike", abs(ml["Bills / Rent"] - 2 * 400) < 1e-6, ml)
check("the forecast pays for the plan to the end of the last budget month", f["horizon"] == "2027-01-07", f["horizon"])
check("the 3 Nov spending (before the budget month began) is not taken off November", ml["Cafes"] > 150)

spend = f["monthly_left"] + sum(v for _, v in f["annual_left"])
parts = f["saved"] + 300 + f["income_left"] - spend + min(f["on_hand"], spend)
check("the forecast is the sum of its parts", abs(f["projected"] - parts) < 1e-6, (f["projected"], parts))
check("the money on hand pays for the plan and is not savings itself",
      f["on_hand"] < spend and abs(f["covered"] - f["on_hand"]) < 1e-6, (f["on_hand"], spend, f["covered"]))
pace = f["run_rate"] * f["months_left"]
check("the pace is on the same basis and over the same stretch, apart",
      abs(f["pace_projected"] - (f["saved"] + 300 + f["income_left"] - pace + min(f["on_hand"], pace))) < 1e-6)

# More on hand than the plan needs: it covers the plan, and the rest is not saved.
mirror.apply(conn, {"account": [acc("rsd", "RSD Bank", RSD, 58500 + 117 * 5000)]})
conn.commit()
rich = numbers.Book(conn, plan_file.load(), datetime.date(2026, 11, 29)).forecast()
check("money left over on 31 December is never counted as saved",
      abs(rich["projected"] - (rich["saved"] + 300 + rich["income_left"])) < 1e-6
      and rich["covered"] < rich["on_hand"], (rich["projected"], rich["saved"], rich["on_hand"]))
mirror.apply(conn, {"account": [acc("rsd", "RSD Bank", RSD, 58500)]})
conn.commit()

s = report.view("status")
check("status names each part and quotes the forecast", f"{f['projected']:,.0f}" in s and "money on hand, for the plan" in s
      and "loans expected back" in s and "not the forecast" in s, s)

# The app's budget: plan − what the budget spent + what the app counts (in-balance, money out only).
cmp_ = {d["name"]: d for d in budgets.compare(b, [], "2026-11", 8)}
cafe_cmp = cmp_["Cafes"]
app = 5850 + 3000 * 1.3          # the RSD account and the card; not the 3 Nov row (before the 8th)
check("the app's budget is the line minus what the budget spent plus what the app counts",
      cafe_cmp["line"] == 23400 and cafe_cmp["plan"] == round(23400 - 5850 + app), cafe_cmp)
check("so the app's left equals the budget's left", round(cafe_cmp["plan"] - app) == round(23400 - 5850))
past = {d["name"]: d for d in budgets.compare(b, [], "2026-10", 8)}
check("a budget month that is over is written as the plan says", past["Cafes"]["plan"] == past["Cafes"]["line"])

# A Zenmoney reminder already puts its payment into the app's plan: the row carries only the rest.
tag = cafe_cmp["tag"]
mk = [{"tag": [tag], "date": "2026-11-09", "state": "processed", "outcome": 1000},
      {"tag": [tag], "date": "2026-12-01", "state": "planned", "outcome": 500},
      {"tag": [tag], "date": "2026-12-10", "state": "planned", "outcome": 700},     # next budget month
      {"tag": [tag], "date": "2026-11-20", "state": "deleted", "outcome": 900}]
withr = {d["name"]: d for d in budgets.compare(b, [], "2026-11", 8, mk)}["Cafes"]
check("a reminder's payment in the budget month is taken off the row, so it is not planned twice",
      withr["plan"] == cafe_cmp["plan"] - 1500, (withr["plan"], cafe_cmp["plan"]))
locked = {d["name"]: d for d in budgets.compare(b, [{"date": "2026-11-01", "tag": tag, "outcome": 1, "outcomeLock": True}],
                                                "2026-11", 8, mk)}["Cafes"]
check("a locked row is the whole plan: reminders are not taken off", locked["plan"] == cafe_cmp["plan"], locked)

# A plan line with no payee is refused in words.
config.PLAN_FILE.write_text(PLAN.replace("payee: Alex\n", ""), encoding="utf-8")
check("a receivable without a payee is a problem, not a guess",
      any("receivable" in p for p in plan_file.load().problems))

print(f"\n{ok} passed, {fails} failed")
sys.exit(1 if fails else 0)

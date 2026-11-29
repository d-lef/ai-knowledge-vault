"""A funded account: money sent to an account outside the
budget counts as what it paid for there, oldest purchases first, by their
category, at the transfer's rate; what it has not paid for yet counts as a
transfer out. The total is exactly what left the budget. No network.
"""
import datetime, sys, tempfile, time
from pathlib import Path

root = Path(tempfile.mkdtemp(prefix="funded-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from finance import config
config.PLAN_FILE = root / "plan.md"
config.FINANCE_DB = root / "finance.db"
config.ZENMONEY_TOKEN = None
config.LOCAL, config.SAVINGS = "RSD", "EUR"
config.local_now = lambda: datetime.datetime(2026, 11, 28, 12, 0)
cfg = config
from finance import mirror, plan as plan_file, numbers

ok = fails = 0
def check(name, cond, detail=""):
    global ok, fails
    ok, fails = ok + bool(cond), fails + (not cond)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"\n      {str(detail)[:900]}"))

EUR, RSD, RUB = 3, 12229, 2
CUR = {"cash": EUR, "rsd": RSD, "card": RUB}
def acc(id, title, ins, bal):
    return dict(id=id, title=title, instrument=ins, balance=bal, archive=False, inBalance=True, savings=False)
def tag(id, title):
    return dict(id=id, title=title, parent=None, showIncome=False, showOutcome=True)
n = 0
def tx(day, out=0, oa=None, inc=0, ia=None, tags=None):
    global n
    n += 1
    return dict(id=f"t{n}", date=day, deleted=False, hold=None, created=n, changed=n,
                outcome=out, outcomeAccount=oa or ia, outcomeInstrument=CUR[oa or ia],
                income=inc, incomeAccount=ia or oa, incomeInstrument=CUR[ia or oa],
                tag=tags, payee=None, comment=None)

answer = {
    "serverTimestamp": 100,
    "instrument": [dict(id=EUR, shortTitle="EUR", rate=100.0), dict(id=RSD, shortTitle="RSD", rate=0.85),
                   dict(id=RUB, shortTitle="RUB", rate=1.0)],
    "account": [acc("cash", "EUR Wallet", EUR, 1000), acc("rsd", "RSD Bank", RSD, 100000),
                acc("card", "Her card", RUB, 0)],
    "tag": [tag("food", "Food"), tag("taxi", "Taxi"), tag("gift", "Gifts")],
    "transaction": [
        tx("2026-11-01", out=50, oa="cash", inc=4000, ia="card"),        # before the first day: a plain transfer out
        tx("2026-11-02", out=900, oa="card", tags=["food"]),             # before the first day: not counted
        tx("2026-11-14", out=3000, oa="card", tags=["food"]),            # bought before the money came
        tx("2026-11-15", out=100, oa="cash", inc=8000, ia="card"),       # 100 EUR -> 8000 RUB (80 a euro)
        tx("2026-11-16", out=4000, oa="card", tags=["taxi"]),
        tx("2026-11-17", out=2000, oa="card"),                           # no category
        tx("2026-11-18", out=3000, oa="card", tags=["gift"]),            # only 2000 of it is paid for
        tx("2026-11-20", out=30, oa="cash", inc=3000, ia="card"),        # 30 EUR -> 3000 RUB (100 a euro)
        tx("2026-11-21", out=5000, oa="rsd", tags=["food"]),             # ordinary spending, untouched
    ],
}
conn = mirror.connect()
mirror.apply(conn, answer)
mirror._set_state(conn, "synced_at", int(time.time()))
conn.commit()

PLAN = """# Plan

## Accounts in the budget
kind: perimeter
accounts: EUR Wallet, RSD Bank
funded: Her card from 2026-11-13
"""
config.PLAN_FILE.write_text(PLAN, encoding="utf-8")
b = numbers.Book(conn, plan_file.load(), datetime.date(2026, 11, 28))
check("the plan line is read with no problem", not b.problems and len(b.funded) == 1, b.problems)

out = [(d, round(e, 4), b.name(k) if k not in (numbers.NONE, numbers.OUT) else k)
       for d, s, r, e, k, t in b.flows() if s < 0]
by = {}
for d, e, k in out:
    by[k] = round(by.get(k, 0) + e, 4)

# The 15 Nov transfer (8000 RUB = 100 EUR) pays for: 14 Nov food 3000 (37.5), 16 Nov taxi 4000 (50),
# 1000 of the 17 Nov uncategorised (12.5). The 20 Nov one (3000 RUB = 30 EUR) pays for the other
# 1000 of the 17th (10) and 2000 of the 18 Nov gift (20); nothing of it is left.
check("food bought before the money came is paid for by it (plus the ordinary food on the budget account)",
      abs(by.get("Food", 0) - (37.5 + b.to_eur(5000, RSD, "2026-11-21"))) < 1e-6, by)
check("taxi counted at the transfer's rate", abs(by.get("Taxi", 0) - 50) < 1e-6, by)
check("a purchase split across two transfers, each at its own rate", abs(by.get(numbers.NONE, 0) - 22.5) < 1e-6, by)
check("only what the money covered of the gift", abs(by.get("Gifts", 0) - 20) < 1e-6, by)
check("the 2 Nov purchase, before the first day, is not counted",
      not any(d == "2026-11-02" for d, _, _ in out), out)
check("the 1 Nov transfer, before the first day, is a transfer out as before",
      any(d == "2026-11-01" and k == numbers.OUT and abs(e - 50) < 1e-6 for d, e, k in out), out)
card = b._by_title["Her card"]
funded_eur = sum(e for d, s, r, e, k, t in b.flows() if s < 0 and t[3] == card)
check("the euros counted are exactly the euros sent", abs(funded_eur - 130) < 1e-6, funded_eur)

# Money sent and not yet spent is a transfer out, on the day it was sent.
answer2 = dict(answer, transaction=answer["transaction"] + [
    tx("2026-11-25", out=40, oa="cash", inc=4000, ia="card")])        # pays the last 1000 RUB of the gift (10 EUR); 30 EUR left
mirror.apply(conn, answer2)
conn.commit()
b = numbers.Book(conn, plan_file.load(), datetime.date(2026, 11, 28))
left = [(d, e) for d, s, r, e, k, t in b.flows() if s < 0 and k == numbers.OUT and d == "2026-11-25"]
check("a later transfer first pays what is still uncovered; the rest is a transfer out on its day",
      len(left) == 1 and abs(left[0][1] - 30) < 1e-6, left)
check("the drill-down shows the purchase, not the transfer",
      any(t[3] == b._by_title["Her card"] and t[1] == "2026-11-16" for d, s, r, e, k, t in b.flows() if s < 0))

# A bad line is reported, not guessed.
config.PLAN_FILE.write_text(PLAN.replace("from 2026-11-13", "since November"), encoding="utf-8")
b = numbers.Book(conn, plan_file.load(), datetime.date(2026, 11, 28))
check("an unreadable funded line is a problem, not a guess", b.problems and not b.funded, b.problems)

print(f"\n{ok} passed, {fails} failed")
sys.exit(1 if fails else 0)

"""Command line onto the engine.

    python -m finance sync [--full]           bring the copy of Zenmoney up to date
    python -m finance status                  savings, the forecast, what runs over plan
    python -m finance pnl [YEAR]              the year: income, monthly and annual lines, unplanned
    python -m finance category NAME [YEAR]    one category by month
    python -m finance transactions [PERIOD] [WORDS...]
                                              entries of a year, a month or 2026-09-01..2026-09-15
    python -m finance debts [NAME]            who owes what, per person, across all years
    python -m finance whatif AMOUNT [NOTE]    what a purchase does to the year: whatif "1500 EUR" sofa
    python -m finance budgets [MONTH]         what Zenmoney's budgets would be set to (dry run)
    python -m finance budgets MONTH --push    write them
    python -m finance check                   read the plan file and list its problems
"""
import sys

from finance import budgets, config, mirror, numbers, plan as plan_file, report


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    try:
        if cmd == "sync":
            print(mirror.sync(full="--full" in rest))
        elif cmd == "status":
            print(report.view("status"))
        elif cmd == "pnl":
            print(report.view("pnl", period=rest[0] if rest else None))
        elif cmd == "category":
            print(report.view("category", category=rest[0] if rest else None, period=rest[1] if rest[1:] else None))
        elif cmd == "transactions":
            print(report.view("transactions", period=rest[0] if rest else None, query=" ".join(rest[1:]) or None))
        elif cmd == "debts":
            print(report.view("debts", query=" ".join(rest) or None))
        elif cmd == "whatif":
            if not rest:
                print("whatif needs an amount, like \"1500 EUR\".")
                return 2
            print(report.whatif(rest[0], " ".join(rest[1:]) or None))
        elif cmd == "check":
            p = plan_file.load()
            if p.missing:
                print(f"No plan at {config.PLAN_FILE}.")
                return 1
            print(f"{len(p.lines)} lines read from {config.PLAN_FILE}.")
            for problem in p.problems:
                print("  " + problem)
            return 1 if p.problems else 0
        elif cmd == "budgets":
            note = mirror.refresh()
            conn = mirror.connect()
            try:
                book = numbers.Book(conn, plan_file.load(), config.local_now().date())
            finally:
                conn.close()
            if note:
                print(note)
            rows, users, markers = budgets.fetch()
            start = next((u.get("monthStartDay") for u in users if not u.get("parent")), None) or 1
            month = next((a for a in rest if not a.startswith("-")), None) or budgets.current_month(book.today, start)
            if "--push" in rest:
                done = budgets.push(book, month, fetched=(rows, users, markers), start_day=start)
                print(f"{month}: {len(done)} budgets written" + "".join(f"\n  {d['name']}: {d['zen']} -> {d['plan']}" for d in done))
            else:
                for d in budgets.compare(book, rows, month, start, markers):
                    print(f"  {d['name']}: Zenmoney {d['zen']}, plan {d['plan']}" + ("" if d["zen"] == d["plan"] else "  <- differs"))
        else:
            print(f"No command '{cmd}'.\n" + __doc__)
            return 2
    except mirror.ZenError as e:
        print(f"NOT DONE. {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

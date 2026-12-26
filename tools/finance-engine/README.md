# finance-engine

Family finance on top of [Zenmoney](https://zenmoney.ru): **the plan is a
markdown file, and every number is computed from it and the ledger when
asked.** One deterministic forecast that every AI quotes, instead of each
chat estimating its own.

Zenmoney stays the ledger (you log there, its bank sync runs there). This
engine keeps a throwaway local copy of it, reads your plan, and answers:

- **Where does the year end?** Savings by 31 December if the plan holds:
  saved so far + loans expected back + income still to come − the plan still
  to pay for (monthly lines by budget month, what is left of each annual
  line). Money on hand in the spending accounts pays for that plan first, and
  what is left of it is never counted as saved. The last three months' pace is
  shown beneath it, never as the forecast.
- **Can we afford it?** `whatif "1500 EUR" sofa`: the same forecast with the
  purchase taken off.
- **The P&L for a year**: income against the schedule, each monthly line
  (plan, average of completed months, fact), each annual line, and what was
  spent outside the plan.
- **Budget months**: a month can start on any day (`month_start: 8`, the day
  the salary comes), and each counts whole, the last one past 31 December too:
  the salary that opens it pays for all of it.
- **Funded accounts**: money sent to an account outside the budget (a
  partner's card) counts as what it paid for there, by category, oldest
  purchases first, at the transfer's rate.
- **Receivables**: a loan counts in the forecast only through a `receivable`
  line, and only what the person still owes by Zenmoney's debt accounts.
- **Refunds** net against their category on the day they arrive; transfers
  out of the budget are spending; a neutral category carries the second leg
  of a correction.
- **Zenmoney's budgets** mirrored from the plan's monthly lines, so the app
  shows what the plan says.
- **What a project cost**: a `## Budget` table in a project's notes against
  the ledger entries attached to it (`finance/budget.py`, a library; the
  attaching is the caller's).

Nothing derived is stored, nothing calls a model, and no account, category
or amount is named in the code: they are all in your plan file.

## Two currencies

The arithmetic runs in a local currency (what you spend in, `RSD` by
default) and a savings currency (what the target and the forecast are in,
`EUR` by default). Exchange rates are your own conversions in Zenmoney,
averaged by month; anything else converts at Zenmoney's rates. Set
`FINANCE_LOCAL_CURRENCY` and `FINANCE_SAVINGS_CURRENCY` for yours.

## Setup

Python 3.11+, standard library only.

```bash
cp -r ai-knowledge-vault/tools/finance-engine ~/finance-engine && cd ~/finance-engine
export ZENMONEY_TOKEN=...        # get one at https://zerro.app/token
export PLAN_FILE=~/knowledge-vault/projects/family-finances/plan.md
export FINANCE_DB=~/finance-engine/data/finance.db   # the default
cp example/plan.md "$PLAN_FILE"  # then rename accounts and categories to yours
python -m finance check          # does the plan read?
python -m finance sync           # first pull: a few seconds
python -m finance status
```

Other commands: `pnl [YEAR]`, `category NAME [YEAR]`,
`transactions [PERIOD] [WORDS]`, `debts [NAME]` (who owes what, all years),
`whatif AMOUNT [NOTE]`,
`budgets [MONTH]` (dry run) and `budgets MONTH --push`. A read refreshes
the copy when it is older than ten minutes, and if Zenmoney is unreachable
it answers from the copy and says how old it is.

Keeping the plan in a knowledge vault means every AI reads and edits the same
plan; wrap `finance.report.view` and `finance.report.whatif` as MCP tools to
give Claude the numbers.

## The plan file

See [example/plan.md](example/plan.md). Each line is a `## YEAR · Name`
heading with `kind:` and `amount:`. The `perimeter` line (no year) lists the
accounts in the budget and the rules: `savings:`, `counts:`, `funded:`,
`month_start:`, `neutral:`. A line that cannot be read is
reported, never silently dropped.

## Tests

No network, no token needed:

```bash
python tests/test_finance.py
python tests/test_forecast.py
python tests/test_funded.py
```

## Layout

| File | What it does |
|---|---|
| `finance/config.py` | settings from the environment |
| `finance/mirror.py` | the local copy of Zenmoney (`/v8/diff/`), writes back whole objects |
| `finance/plan.py` | reads the plan file; `with_amount` edits one line |
| `finance/numbers.py` | every number: flows, balances, P&L, receivables, budget months, the forecast |
| `finance/report.py` | the numbers as compact text for a model and a person |
| `finance/budgets.py` | the plan's monthly lines into Zenmoney's budgets |
| `finance/budget.py` | a project's budget table against the payments attached to it |

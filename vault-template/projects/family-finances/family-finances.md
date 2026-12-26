---
project: family-finances
access: edit
status: area
---

# Family finances

*(Example area. Every figure is fictional.)*

The family's money: the plan, the rules, and the conclusions. **Not the
transactions or balances**: those live in the bank or the budget app and are
queried, never copied here.

- [plan](plan.md): the budget lines for the year, the savings target, the
  income schedule. The source of truth for the plan; a budget app or a table
  view is drawn from it.
- [categories](categories.md): what each spending category means, so every AI
  files a purchase the same way.

## How an AI answers a money question

1. **Numbers are computed, never estimated.** Spending, savings and the
   year-end forecast come from a tool that reads the bank data and this plan.
   If there is no such tool, say the number is not available rather than
   adding it up in the chat.
2. **One forecast.** The year-end savings forecast is computed one way, by
   code, from the plan (below). Every AI quotes that number. Never offer a
   second number from a different method (a recent average, a guess); if the
   recent pace differs, show it on its own line, labelled as the pace.
3. **"Can we afford X?"** is the forecast less X, against the target. Say the
   result, what it does to the target, and which plan lines could absorb it.
   A purchase spread over months is subtracted month by month.
4. **The plan changes by a write to [plan](plan.md)**, with a `from:` month,
   so the history stays and the forecast follows.

## The forecast

```
savings on 31 December
  = saved so far (the accounts named on the plan's `savings:` line, now
    against 1 January)
  + income still to come, from the plan's income schedule
  - the plan still to pay for:
      monthly lines still to come, budget month by budget month
      + what is left of each annual line: max(plan - spent, 0)
  + money on hand in the spending accounts, up to what that plan needs
```

- **Budget months run salary day to salary day** (`month_start:` on the plan's
  perimeter line). The month under way counts what is left of its line after
  what was spent in it, never below zero; later months count their line.
- **A budget month counts whole**, the last one too, though it runs past
  31 December: the salary that opens it pays for all of it, so that money is
  spoken for before any of it can be saved.
- **Savings are the savings accounts and nothing else.** Money in the spending
  accounts pays for the plan first; what is left of it on 31 December is not
  counted as saved.
- Spending in a category with no plan line is shown as unplanned when it
  happens, and is not forecast.
- Exchange rates come from the family's own conversions, not a typed table.

## Shared
- <e.g. Savings target and why it matters this year> *(direct, as_of YYYY-MM-DD)*

## Me
- <spending only one person cares about> *(direct)*

## Them
- <the partner's view, as reported> *(proxy)*

## Unresolved
- <a money disagreement, with both positions> *(direct)*

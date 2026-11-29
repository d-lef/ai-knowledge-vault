---
project: family-finances
---

# Plan

*(Example. Every figure is fictional.)*

The year's plan, one entry per line of the budget. The source of truth: a
budget app's per-category budgets and any table view are written from this
file, never the other way round. Raising a line is a write here, with a
`from:` month, so the change has a date and an author in git.

## Entry shape

```markdown
## 2027 · Food and groceries
kind: monthly
amount: 600 EUR
fixed: no
```

- The heading is `<year> · <category>`, the category exactly as named in
  [categories](categories.md) and the budget app.
- **kind** (required): `monthly` (a limit every budget month), `annual` (one
  amount for the year, spent unevenly: holidays, health), `income` (expected
  money in), `target` (the savings goal).
- **amount** (required): the number and the currency it was decided in. An
  income line may give a schedule: `3000 EUR ×6, 3200 EUR ×6`.
- **from**: the first month the line applies, `YYYY-MM`. A line that changes
  mid-year gets a second entry with a later `from:`; the latest one that has
  started is in force. The earlier entry stays.
- **fixed**: `yes` for bills paid early in the month (rent, utilities); they
  count in full in the forecast for any month that starts before year end.

```schema
under: Items
kind*: monthly | annual | income | target
amount*:
from:
fixed: yes | no
```

## Perimeter

Which accounts the numbers cover, and how the month runs:

- savings: Savings account, Cash EUR
- spending: Joint current account, Sam's card, Alex's card
- month_start: 25 (salary day; the budget month that starts on 25 March is "March")
- neutral: Transfers (money moved between our own accounts; never spending)

# Items

## 2027 · Savings
kind: target
amount: 10000 EUR

## 2027 · Income
kind: income
amount: 3000 EUR ×6, 3200 EUR ×6

## 2027 · Rent and utilities
kind: monthly
amount: 1100 EUR
fixed: yes

## 2027 · Food and groceries
kind: monthly
amount: 600 EUR
fixed: no

## 2027 · Food and groceries
kind: monthly
amount: 550 EUR
from: 2027-07
fixed: no

## 2027 · Eating out and leisure
kind: monthly
amount: 250 EUR
fixed: no

## 2027 · Transport
kind: monthly
amount: 120 EUR
fixed: no

## 2027 · Health
kind: annual
amount: 1200 EUR

## 2027 · Travel
kind: annual
amount: 3000 EUR

## 2027 · Large one-off purchases
kind: annual
amount: 1500 EUR

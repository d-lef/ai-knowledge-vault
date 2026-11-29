# Family finance plan (example)

A fictional household that spends in dinars and saves in euros. Every heading
with a `kind:` line is a plan line; any other heading is prose and is skipped.
Names of accounts and categories must match Zenmoney's exactly. A category
line covers its children: `Travel` covers `Travel / Tickets`.

Kinds: `perimeter` (once, no year), `target`, `income`, `monthly`, `annual`,
`deposit`, `receivable`. Amounts are `40000 RSD`, or a schedule
`3000 EUR x4, 3500 EUR x8` (one amount per payment). A monthly line changed
in the middle of the year is a second line with `from: YYYY-MM`, so the
months already lived keep the plan they were lived under.

## Accounts in the budget
kind: perimeter
accounts: Main card, Cash, Savings account
savings: Savings account
counts: Partner cash = Partner / Pocket money
fixed: Bills
month_start: 1
neutral: Correction

## 2026 · Savings
kind: target
amount: 6000 EUR

## 2026 · Salary
kind: income
amount: 2500 EUR x12

## 2026 · Bills / Rent
kind: monthly
amount: 60000 RSD

## 2026 · Bills / Utilities
kind: monthly
amount: 15000 RSD

## 2026 · Flexible / Groceries
kind: monthly
amount: 40000 RSD

## 2026 · Flexible / Groceries
kind: monthly
amount: 45000 RSD
from: 2026-07

## 2026 · Flexible / Cafes
kind: monthly
amount: 15000 RSD

## 2026 · Partner / Pocket money
kind: monthly
amount: 20000 RSD

## 2026 · Travel
kind: annual
amount: 3000 EUR

## 2026 · Gifts
kind: annual
amount: 600 EUR

## 2026 · Term deposit
kind: deposit
amount: 2000 EUR

## 2026 · Loan to Alex
kind: receivable
amount: 300 EUR
payee: Alex
by: 2026-12-31

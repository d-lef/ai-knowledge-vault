---
project: family-finances
---

# Categories

*(Example. Replace with your own categories, named exactly as in your budget
app.)*

What each category means, so every AI files a purchase the same way and a
plan line means the same thing every month. **Rules, not transactions.** When
a purchase is filed wrongly and the owner corrects it, the rule that would
have filed it right goes here, the same turn, with its date.

How a transaction gets its category, in order:
1. The family's own history: the category this merchant's earlier purchases
   carry.
2. The rules below.
3. If neither decides, ask the owner once, then add the rule.

## Rent and utilities
- Rent, electricity, water, heating, internet, phone plans. *(direct)*
- Paid early in the budget month, so the plan marks it `fixed: yes`. *(direct)*

## Food and groceries
- Supermarkets, markets, bakeries, food delivered to cook at home. *(direct)*
- A supermarket receipt that is mostly household goods still goes here; not
  worth splitting under ~20 EUR. *(direct, as_of YYYY-MM-DD)*

## Eating out and leisure
- Restaurants, cafes, takeaway, cinema, concerts, hobbies. *(direct)*
- Tickets resold later: the money back is a **refund in this category**, dated
  when it arrived; the purchase stays as it was. A refund is never income.
  *(direct)*

## Transport
- Public transport, taxis, fuel, parking. Flights and trains for a trip go to
  Travel. *(direct)*

## Health
- Doctors, labs, pharmacy, dental, glasses, health devices. An annual line:
  spent unevenly, judged over the year. *(direct)*

## Travel
- Everything for a trip: transport there and back, nights, insurance, the
  trip's meals. The trip's project notes say what it cost. *(direct)*

## Large one-off purchases
- A single purchase over ~300 EUR that is not travel or health: furniture,
  a laptop. Ask "can we afford it" first (the forecast in
  [family-finances](family-finances.md)). *(direct)*

## Transfers (neutral)
- Money moved between our own accounts, cash withdrawals, currency
  conversions. Never spending, never income. *(direct)*

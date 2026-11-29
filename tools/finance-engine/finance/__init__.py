"""Family finance on top of Zenmoney: a plan in markdown, one deterministic forecast.

Zenmoney is the ledger. This package keeps a copy of it that can be thrown
away (`mirror`), reads the plan from a markdown file (`plan`), and computes
every number from the two when asked (`numbers`); `report` turns them into
text, `budgets` mirrors the plan's monthly lines into Zenmoney's budgets, and
`budget` compares a project's budget table with the payments attached to it.
Nothing derived is stored, and nothing here calls a model.

Settings come from the environment (`config`). Run `python -m finance --help`.
"""

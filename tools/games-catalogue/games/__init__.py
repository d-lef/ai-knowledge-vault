"""Games: a catalogue of what can be played, and what it costs.

A copy of the UK PlayStation Store and of Steam, in `data/games.db` (or
`GAMES_DB`), made new every night by `python -m games sync`. It is a cache:
deleting the file costs one sync and our own record of past prices.

Nothing in this package knows about you. What you have played and what you
think of it is your taste ledger; the caller hands it to the search as a list
of titles and verdicts (`query.search(ledger=...)`, or `--ledger` on the
command line), and the search leaves those games out and names them.
"""

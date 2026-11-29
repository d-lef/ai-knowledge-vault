---
project: me
---

# Taste ledger

Everything read, watched or played, so that nothing already consumed is ever
recommended, and so that the *reasons* accumulate.

Standing preferences live in [taste](taste.md). This file is items only.

## Entry shape

```markdown
## The Left Hand of Darkness
kind: book
verdict: loved
when: 2024 (year)
why: The slow strangeness of the planet, and a friendship that takes the
     whole book to arrive.
```

- **title**: the `##` heading.
- **kind** (required): `book` · `film` · `series` · `game`. What it is to do and
  for how long ("a film tonight" and "a series to start" are different
  requests). Not a genre.
- **verdict** (required): see below.
- **why**: required in spirit for `gamechanger`, `loved`, `waste` and `dropped`.
  **The payload.** Everything else is bookkeeping.
- **when**: optional. An anchor plus a grain, `2024 (year)`, `2025-07 (month)`,
  or a phrase (`as a teenager`). Omit it if unknown; never ask for a date the
  owner does not have.
- **by**: optional. Author or director, only where it disambiguates.

**Group** a series, trilogy or franchise run in one entry while the verdict and
reasons hold; **split** the moment a part earns a different verdict, and name
the split in the heading.

### Verdicts

How it landed:
- `gamechanger`: changed something, not merely entertained. The bar; rare.
- `loved`: wants more of this.
- `mixed`: good and bad together; not seeking more. The `why` says which half is which.
- `waste`: regrets the time. Its `why` is a filter rule in waiting.

Where it stands:
- `active`: consuming it now, no verdict yet.
- `paused`: started and stopped for a reason other than disliking it.
- `dropped`: abandoned partway, with an opinion why.
- `refused`: decided against without consuming it.
- `queued`: wants to, has not yet.

The write tool enforces this block on every entry a write adds or changes.
Change a value here and in the list above together.

```schema
under: Items
kind*: book | film | series | game
verdict*: gamechanger | loved | mixed | waste | active | paused | dropped | refused | queued
why:
when:
by:
```

# Items

<!-- Two example entries. Delete them when you add your own. -->

## The Left Hand of Darkness
kind: book
verdict: loved
when: 2024 (year)
why: The slow strangeness of the planet, and a friendship that takes the
     whole book to arrive.

## Example Long Series, seasons 1-2
kind: series
verdict: paused
why: Watched two of five seasons; stopped for time, not for dislike.

---
project: health
---

# Health opinions

What a clinician **concluded**: a diagnosis, a cause, a recommendation. Each has
a status. **Never deleted**: a refuted opinion is the record of why something
was ruled out. A doctor's paper records what the doctor wrote, not what is true.
One entry per conclusion: a visit that gives a diagnosis and two
recommendations makes three entries, each with its own status. Spoken
conclusions count as much as written ones.

## Entry shape

```markdown
## Tension-type headache
by: <doctor, specialty>
date: 2027-02-10
about: diagnosis
status: open
basis: history and exam; no imaging
file: <where the letter is>

- Advised: <what was advised>
```

- **by** (required): who concluded it.
- **date** (required): when.
- **about** (required): `diagnosis` · `cause` · `recommendation`.
- **status** (required): `open` (not yet tested) · `supported` (later evidence
  agrees) · `refuted` (later evidence contradicts; say what) · `superseded`
  (replaced by a later opinion; name it).
- **basis**: what it rested on (exam, a test, history only).
- **file**: where the original is.

Change the status with `replace_section`, and say in a bullet what changed it
and when.

```schema
under: Items
by*:
date*:
about*: diagnosis | cause | recommendation
status*: open | supported | refuted | superseded
basis:
file:
```

# Items

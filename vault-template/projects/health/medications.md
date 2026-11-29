---
project: health
---

# Medications

What was **taken**, for what, and how faithfully. Supplements too. An entry is
one course of one drug; a new dose is a new entry. A prescription is entered
the day it is written, `taken: not taken` until it is started, so the method
can judge it by its result (method, rule 4). The predicted effect and how it
will be judged go in the problem's project notes.

## Entry shape

```markdown
## Ibuprofen 400 mg
from: 2027-02-10
to: 2027-02-17
dose: 400 mg up to three times a day, with food
by: <who prescribed it, or "self">
for: headaches
taken: partly

- Stopped early: stomach discomfort on day 4.
```

- **from** (required): start date, YYYY-MM-DD (or YYYY-MM if that is all that is known).
- **to**: end date; omit while ongoing.
- **dose**, **by**, **for**: as prescribed, who prescribed it, what it was for.
- **taken** (required): `as prescribed` · `partly` · `not taken` · `unknown`.
  A course that was not taken still gets an entry: "the drug did not work" and
  "the drug was never taken" are different facts.

```schema
under: Items
from*:
to:
dose:
by:
for:
taken*: as prescribed | partly | not taken | unknown
```

# Items

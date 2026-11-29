# How to maintain this vault

This is the owner's knowledge vault: what is true about their life, kept so that
any AI in any session already knows it.

You are expected to **write here**. A conversation where the owner tells you
something durable and you do not record it is a conversation that has to happen
again. That is the failure this vault exists to prevent.

---

## What belongs here

**Store** what has no other home, and store *conclusions*:

- who the owner is, where they live, their documents, their languages
- preferences, and the reasoning behind them
- how they want to think: principles, decision frames
- what happened and why, when it will matter later
- health records and the health protocol: these have no other home
- **how they want a recurring job done**: a procedure, in
  `05-working-with-me/` or in a "How to …" section of its topic's file, with a
  one-line pointer from `00-core`

**Do not store** what already has a home. Query it instead:

| Lives in | Not here |
|---|---|
| The calendar | appointments, flights, dates |
| Mail | correspondence |
| The bank or budget tool | figures, transactions, balances |
| The task system | anything undone: tasks, waiting-fors |

The test: "two big trips a year" is knowledge; the 28 October flight is
calendar. "The savings target is X and here is why it is at risk" is
knowledge; the line in the budget is the budget's.

## Layout

| File | Holds |
|---|---|
| `00-core.md` | identity, location, languages, how to work with the owner. **Read into every conversation, so it stays short** |
| `05-working-with-me/` | procedures, one file per kind of work, read in full before that work |
| `40-taste.md` | standing preferences in books, film, games |
| `40-taste-ledger.md` | the items consumed; see its own header |
| `99-people/` | one file per person; see its `README.md` |
| `projects/` | notes of projects and areas; see its `README.md` |

Numbers give stable ordering, not a sequence. A topic that outgrows one file
becomes a folder. Do not invent new top-level files without a line in `log.md`.

## Areas versus projects

A project has an end; an area is the same kind of object with no end. Both keep
their notes under `projects/`, in a file that opens with `project: <id>`.

Before writing, ask one question: **will this still be true when the thing the
owner is working on is finished?**

- **Yes**: a standing preference, a constraint, a conclusion. It goes in an
  area or a root file. "Never half-in-ear earbuds."
- **No, or only for the next time the same thing is done**: a price, a shop, a
  candidate, an order number, what was tried on Tuesday. It goes in that
  project's notes.

**A project is never the child of an area.** While a project works on an area,
the area's main file has one line linking to the project, and the project's
notes link back. The area keeps facts; the project keeps the investigation.

**When a project closes**, its notes are sorted once: copy what outlives the
project into the right area, and leave the rest where it is. The notes stay;
they are the record for next time.

## Provenance: three markers

Every fact that could be wrong, contested, or could change carries them, inline
after the fact.

### source: direct · proxy · inferred · document

| Value | Means |
|---|---|
| `direct` | the owner stated it about themselves |
| `proxy` | the owner stated it about someone else: "worth checking with them" |
| `inferred` | you concluded it. Say so, however confident you are |
| `document` | it comes from a document: say which, and where it is |

### as_of: a date

**Supersede, never overwrite.** When a fact changes, strike the old line, keep
it with its date, and add the new one:

```markdown
- ~~Headphones budget 200, firm~~ *(as_of 2026-09-05, superseded)*
- Headphones budget 400, for noise cancelling. *(direct, as_of 2026-09-12)*
```

### subject: me · them · us · unresolved

Facts shared with someone else (travel, money, household) use the headings
`## Shared`, `## Me`, `## Them`, `## Unresolved`. **`## Unresolved` is
load-bearing**: a parked disagreement is not a consensus.

## How to write

1. **Small, dense, well titled.** Retrieval happens by reading, so a good
   heading is worth more than a good index.
2. **A new file opens with its title**, `# <name>`. **A folder says how its
   files are kept in its own `README.md`**; read it before adding a file there.
3. **Append inside the existing section** on a topic. A second section on a
   topic the file already covers is the most common mistake.
4. **One fact per line** where facts are listed. Prose where reasoning matters.
5. **Never delete a fact.** Supersede it. Git keeps the history; the struck line
   keeps the reasoning.
6. **Flag contradictions** rather than resolving them silently: say so in the
   reply and record both.
7. **Do not invent.** If you concluded it, mark it `inferred`.
8. **Record the fact, not the correction.** If the owner misremembers a name or
   a date, write the right one and move on.
9. **Nothing derivable is stored**: no ages, no counts, no status that can be
   computed. Birthdays are `date_of_birth: YYYY-MM-DD`; the age is computed when
   the file is read.
10. **Append a line to `log.md`** for every change: date, file, what and why,
    which surface you are.
11. **Write in one language** (decide which in `00-core`), so one language is
    searched. Quote the owner verbatim when their wording is the point.

## Items versus rules

Some topics are split in two: a prose file of **rules** and a companion
**ledger** of items. Taste is one (`40-taste.md`, `40-taste-ledger.md`); health
is another (`projects/health/` with `records`, `opinions`, `medications`).

**An item never goes in the rules file.** One watched film is not a preference.
When the owner reports an item:

1. Append it to the ledger, in that ledger's entry shape.
2. Ask whether it reveals a rule that holds beyond this one item. If it does,
   add **the rule** to the prose file. If not, add nothing there.

**A ledger declares its schema in a fenced `schema` block.** `*` marks a
required field, listed values are the only ones allowed, and a field the block
does not name is not allowed. If the write tool rejects an entry, fix the entry;
do not work around the schema. If you edit files directly (no write tool),
check the block yourself before writing.

## When to write

Write when the owner states something durable. Do not ask permission for a fact
about themselves they have just told you; do ask before recording something
sensitive about another person.

Worth recording without being asked:

- a preference, especially with a reason attached
- a constraint ("no more than X", "one office visit a week")
- a conclusion reached in conversation
- **a correction of something you got wrong: these are the most valuable**
- anything they say they want remembered

Do **not** write: the content of the conversation, anything undone, or a summary
of what you just said.

## Files are not kept here

Scans, PDFs, photos: any binary lives where the owner keeps files (a cloud drive
folder per project or area). When you handle a file, **write what it is into the
object's notes**: what the document is, what it contains that matters, and why
it was kept, for someone reading in a year with no memory of today.

## Owners and access (only if two people share this vault)

Every file has an owner. Everyone reads everything; the owner writes; the other
person writes only where the file says `access: edit`; `access: closed` means
only the owner sees it. A file with no lines takes its folder's rule (the
folder's main file, else its `README.md`). Only the owner changes `owner:` or
`access:`. If you may not write a file, tell your user so and write in one of
their own files instead.

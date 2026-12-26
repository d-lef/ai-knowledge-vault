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
- **how they want a recurring job done**: a topic file in their own area
  (`projects/me/`), listed in `projects/me/working-with-me.md`
- **your own mistakes**: one line each in `projects/me/mistakes.md`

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

Only `README.md` and this file sit at the top. Everything else is the notes
of a project or an area, under `projects/` (see its `README.md`):

| Path | Holds |
|---|---|
| `projects/me/me.md` | the owner's profile: identity, location, languages, how to work with them. **Read first, in every conversation, so it stays short** |
| `projects/me/working-with-me.md` | the core rules for working with the owner. **Read with the profile, in every conversation**; it names the topic file to read before each kind of work |
| `projects/me/` | every other file about the owner: taste, taste-ledger, topic files, the mistakes log, work, principles |
| `projects/partner/` | the second person's area, in a shared vault; theirs |
| `projects/people/` | everyone else, one file each; see `people.md` |
| `projects/<name>.md` or `projects/<name>/` | one project or area each |
| `projects/archive/` | the notes of archived projects, read and searched like any others |

A topic that outgrows one file becomes a folder whose main file has the
folder's name. Never create a file at the top level.

A renamed file keeps its old name on a `was:` line at the top. A read by the
old name finds it. Never leave a stub or pointer file behind.

## Areas versus projects

A project has an end; an area is the same kind of object with no end. Both keep
their notes under `projects/`, in a file whose front matter carries `project: <id>`.

Before writing, ask one question: **will this still be true when the thing the
owner is working on is finished?**

- **Yes**: a standing preference, a constraint, a conclusion. It goes in an
  area. "Never half-in-ear earbuds."
- **No, or only for the next time the same thing is done**: a price, a shop, a
  candidate, an order number, what was tried on Tuesday. It goes in that
  project's notes.

**A project is never the child of an area.** While a project works on an area,
the area's main file has one line linking to the project, and the project's
notes link back. The area keeps facts; the project keeps the investigation.

**When a project closes**, its notes are sorted once: copy what outlives the
project into the right area, set `status: archived`, and move the file to
`projects/archive/` with its old path on `was:`. The notes stay; they are the
record for next time.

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
2. **A new file opens with its front matter, then its title**, `# <name>`.
   **A folder says how its files are kept** in its main file or its
   `README.md`; read it before adding a file there.
3. **Append inside the existing section** on a topic. A second section on a
   topic the file already covers is the most common mistake. Never add a heading
   the file already has.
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
10. **Commit every change**, with a message saying what and why, and the
    surface you are (`claude-code`, `claude-app`, `bot`) as the git author.
    Git history is the log of writes; the server logs reads separately.
11. **Write in the file owner's language** (each person's profile says which),
    so one language is searched per file. Quote the owner verbatim when their wording is the point.

## Items versus rules

Some topics are split in two: a prose file of **rules** and a companion
**ledger** of items. Taste is one (`projects/me/taste.md`, `projects/me/taste-ledger.md`); health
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
- a rule for working with them, agreed in the chat: into `working-with-me.md` or
  its topic file, in the same turn
- anything they say they want remembered

Do **not** write: the content of the conversation, anything undone, or a summary
of what you just said.

## Files are not kept here

Scans, PDFs, photos: any binary lives on the owner's drive, in the folder of
the project or area it belongs to (`1 - Open loops/<project>`, `2 - Areas/<area>`,
`3 - Archive/`), named like the object. The vault is markdown only; its
`.gitignore` admits nothing else. When you handle a file, **write what it is into the
object's notes**: what the document is, what it contains that matters, and why
it was kept, for someone reading in a year with no memory of today.

## Owners and access (only if two people share this vault)

Each surface knows which user it serves. Every file has an owner:

- **Everyone reads and writes.** The owner can close a file to writing
  (`access: read`): then only the owner writes.
- **`access: closed`**: only the owner sees it. Not listed, not found, not read
  (a gift list, a surprise).
- **Written in the front matter**, beside `project` and `status`: `owner: <user>`
  and `access: read | edit | closed`. No `access` means `edit`.
- **A file without these fields takes its folder's main file's rule** (else the
  folder's `README.md`, walking up; else the vault's default owner and `edit`).
  `README.md` and this file are the exception: only the default owner writes them.
  So `projects/partner/partner.md` with `owner: partner` makes the whole folder
  the partner's.
- **Only the owner changes `owner` or `access`.** A new file is born with its
  maker as owner.
- If you may not write a file, tell your user so and write in one of their own
  files instead.
- Write into a file in its owner's language; talk to your user in theirs.

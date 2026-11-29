# The LifeOS method

How a personal knowledge vault is organised so that every AI you use shares one
memory, and why each rule is the way it is.

## 1. One memory, many surfaces

The problem is not retrieval; it is absence. Every AI conversation starts from
zero, and whatever is learned in it evaporates. The fix is one store that every
surface reads and writes: the phone app, the desktop app, Claude Code, a bot.

- **One working tree.** The vault lives in one place (a server, usually) and
  every surface reaches it through the same tools. Two clones written by two
  AIs diverge within the hour. A git remote keeps an off-site copy; every write
  pushes to it.
- **No AI in the store.** No embeddings, no extraction model. The store is
  files and git, so it costs nothing, survives any provider, and behaves the
  same under any model. The intelligence is whichever model is driving.
- **The core file is injected, not fetched.** `00-core.md` goes into every
  conversation, whether or not the model thinks to ask. A model cannot be
  relied on to call a read tool unprompted; a few hundred words of context can.

### Why not a vector store, a graph, or a database

- **Vector search cannot express negation or enumeration.** "What have I *not*
  read?" is the first question a taste ledger must answer, and similarity
  search cannot answer it. At personal scale (hundreds of entries) the model
  reads the whole file and does the set difference itself.
- **Auto-extracted knowledge graphs produce junk at this scale.** The useful
  idea in them, that a fact has a time it was true and a time it was learned,
  is kept as two inline markers (provenance and `as_of`), not a graph database.
- **A relational database cannot hold most of what matters**: how you think,
  why a decision went the way it did, what your partner will not tolerate on a
  trip. You cannot read or dictate corrections to a table.
- **Add an index only when it is earned.** When a ledger passes roughly 500
  entries or 25,000 tokens, build an index beside it. The markdown stays the
  source of truth; delete the index and it rebuilds.

## 2. Layout

```
AGENTS.md          how an AI must write here (the schema of the vault)
index.md           navigation
log.md             what changed, when, and by which surface
00-core.md         who you are and how to work with you. Read into every conversation
05-working-with-me/  procedures: how a recurring kind of work is done
40-taste.md        standing preferences in books, film, games
40-taste-ledger.md the items consumed, with a schema
60-principles.md   how you want to think (optional)
99-people/         one file per person
projects/          notes of every project and area
```

Numbers give stable ordering and stable reference, not a sequence. A topic that
outgrows one file becomes a folder.

**What goes in `00-core.md`.** Who you are and how to work with you, plus a
one-line pointer to everything else. It is in every prompt, so it must stay
short. Document numbers, a purchase diary or the details of one trip do not
belong there: they are read when needed from their own files.

## 3. Projects and areas: PARA on one object

PARA usually means Projects, Areas, Resources, Archive. LifeOS uses three:
**open loops (projects), areas, archive**, and no Resources. The test for being
in the system at all is **actionability**: something is being done, or kept at
a standard, and what is written helps do it. What is neither is not archived;
it is somewhere else.

- **A project and an area are one object.** A project has an end; an area does
  not (household, health, money, documents). Either can be archived. There is
  no second mechanism for areas.
- **A project is never the child of an area.** They sit at the same level. When
  a project works on an area (fixing a back problem, under health), the area's
  notes carry one line linking to the project, and the project links back. The
  area keeps facts; the project keeps the investigation: the hypotheses, the
  experiments, what was tried. When the project closes, what outlives it is
  copied into the area.
- **Names.** A project is named for what is being done ("Get back in shape",
  "Renew the passport"). An area is a noun ("Household", "Health"). Trips are a
  fine exception: "Trip to Lisbon".
- **Notes live under `projects/`.** A file opens with `project: <id>`, the
  object's id in your task system, or a short slug if you have none. An object
  with several files gets a folder whose main file has the folder's name
  (`projects/health/health.md` beside `projects/health/records.md`).
- **Old names are kept** on a `was:` line, so a read by an old name still finds
  the file.
- **Where a fact goes.** Ask: *will this still be true when the thing being
  worked on is finished?* Yes: a standing preference, a constraint, a
  conclusion, so it goes in an area or a root file. No: a price, a candidate,
  an order number, what was tried on Tuesday, so it goes in the project's notes.
- **Anything undone is a task, not a line in the notes.** If you run a task
  system, the vault holds what is true and the task system holds what is
  undone; a project's notes join the two.
- **Files (scans, PDFs) are not stored in the vault.** They live wherever your
  files already live (a cloud drive folder per project or area). When an AI
  handles a file, it writes what the file is and what in it matters into the
  object's notes. The note is what gets read later.

## 4. Provenance: who said it, and when

Every fact that could be wrong, contested, or could change carries markers,
inline after the fact.

| Marker | Means |
|---|---|
| *(direct)* | the owner said it about themselves |
| *(proxy)* | the owner said it about someone else. "Worth checking with them" |
| *(inferred)* | an AI concluded it. However confident, it is marked |
| *(document)* | it comes from a document; say which |

Plus `as_of` with a date.

- **Supersede, never overwrite.** When a fact changes, strike the old line, keep
  it with its date, and add the new one. A budget ceiling that went from 200 to
  400 in one afternoon is a fact with a history, and the history is what lets an
  AI push back next time.
- **Keep disagreements.** Facts shared by two people go under `## Shared`,
  `## Me`, `## Them`, `## Unresolved`. Merging everything into "we" destroys the
  entries that do the work. A parked argument is not a consensus.
- **Trust tiers.** In health, a lab result outranks a doctor's remark, which
  outranks an internet diet. `inferred` never outranks either.

## 5. Ledgers: items with a schema

Some topics split in two: a prose file of **rules** and a companion file of
**items**. Taste is the classic one: `40-taste.md` says what you like and why;
`40-taste-ledger.md` lists every book, film and game with a verdict.

- **An item never goes in the rules file.** One film is not a preference. When
  an item is reported, it goes in the ledger; then the AI asks whether it
  reveals a rule that holds beyond this item, and only then adds the rule.
- **The ledger declares its schema in a fenced block, and the write tool
  enforces it:**

  ````
  ```schema
  under: Items
  kind*: book | film | series | game
  verdict*: gamechanger | loved | mixed | waste | active | paused | dropped | refused | queued
  why:
  when:
  by:
  ```
  ````

  `under` names the section holding the entries (a top-level `# Items`
  heading); each entry is a `##` heading under it, followed by `key: value` lines. `*` marks a required field; listed values are
  the only ones allowed; a bare field is free text; a field the block does not
  name is refused. A rejected write comes back with the allowed values, so the
  model is corrected by the file instead of believed.
- **The schema lives in the file, not in the tool.** The tool knows no field of
  any ledger. A new ledger is a new file with its own block.
- **Only entries a write adds or changes are checked**, so one old bad entry
  does not block every later write.
- **An enum, not a score.** A 1-10 score carries almost no information next to a
  sentence of *why*, and an uncalibrated scale drifts. The *why* is the payload.
- **The test for a new field or value: does the output differ?** A distinction
  can be true and still not worth a field. What earns one is a different
  recommendation, not a different feeling.

## 6. People

`99-people/` holds one file per person you need to remember something about:
family, friends, colleagues, your barber.

- The file opens with `# <the name you use for them>` and then **one line
  saying who they are to you**. That line is what the list of people shows, so
  an AI knows who exists without opening every file.
- Every other fact (email, phone, address, what they like) is a bullet in their
  file, marked *(proxy)*.
- A birthday is `date_of_birth: YYYY-MM-DD`. **Never an age**: the read tool
  renders "age 57, birthday in 294 days" on the way out. A `date_of_death`
  switches it to "died …, aged …". A derived value must know when deriving it
  is wrong.
- A group is a section in `groups.md` listing members by name; their details
  stay in their own files.
- **Nothing derivable is stored**, anywhere: no ages, no counts, no status that
  can be computed. Stored derivations drift, and a confidently wrong age is
  worse than none.

## 7. Reads never dead-end

- A read with no arguments returns the index, the list of files, one line per
  person, and the open projects and areas.
- A read of a name that does not exist returns that same menu, with a near
  match if there is exactly one.
- Search returns the best sections with their heading paths, then pointers to
  the rest, within a fixed budget. It is still keyword search (with ranking by
  rarity and matching across scripts), never embeddings.
- A folder says how its files are kept in its own `README.md`, shown with the
  list and with any refusal. The rules for an area live in the area, so every
  surface sees them, not just one agent's instructions.

## 8. Writing

- **Small, dense, well titled.** Retrieval happens by reading; a good heading is
  worth more than a good index.
- **A new file opens with its title**, `# <name>`. The tool refuses one that
  does not.
- **Append inside the existing section** on a topic rather than starting a
  second one. A second section on a topic the file already covers is the most
  common mistake.
- **One fact per line** where facts are listed; prose where reasoning matters.
- **Record the fact, not the correction.** If the owner misremembers, write the
  right fact and move on.
- **Do not write**: the conversation itself, a summary of what the AI just said,
  anything undone, or copies of data that lives elsewhere (calendar, mail, bank).
- **Every write records which surface made it** (git author and a column in
  `log.md`), so "who writes best?" can be answered from the history.

## 9. Skills as files

How you want a recurring kind of work done (writing as you, planning a trip,
laying out travel in the calendar) is a **file in the vault**, read in full
before that work. Not a skill inside one assistant, which only that assistant
sees.

- One file per kind of work, in `05-working-with-me/`, or under the area it
  belongs to (`projects/travel.md`, section "How to plan a trip").
- `00-core.md` carries a one-line pointer to each, because it is the one file
  every session is given.
- A correction the owner makes is written into that file, in the same turn,
  with its date. Not into a session's private memory.

## 10. Health: an area with a method

Health is the area where a confident wrong answer costs most, so it gets a
procedure as well as facts.

- **`method.md`**: how any AI must reason about the owner's health. The owner's
  own rules first; the record before the answer; protocols for a new symptom,
  for re-evaluating a diagnosis, for reading a lab result; a challenger pass
  before any substantive conclusion; how to weigh sources; red flags that
  override everything; how to communicate. Every AI reads it before reasoning
  about a symptom, result, doctor, drug or treatment.
- **Three ledgers**, each with a schema:
  - `records.md`: what was **measured** (labs, imaging, endoscopy, pathology).
  - `opinions.md`: what a clinician **concluded**, each with a status (open,
    supported, refuted, superseded). Never deleted.
  - `medications.md`: what was **taken**, and how faithfully.
- **A doctor's paper records what the doctor wrote, not what is true.** A
  conclusion is an opinion, not a record. Doctors are inputs; so are the
  owner's own theories.
- **The area keeps facts; problems are projects.** A problem being worked on
  (recurring headaches) is its own project with the hypotheses and experiments,
  linked from the area.

## 11. Two people, one vault

The point of sharing is that both people's AIs see the family context and the
shared projects. The rule is the one every file system has:

- **Every file has an owner.** Everyone reads everything; the owner reads and
  writes; the other person writes only where the owner shared it for editing.
- **A closed file** is seen only by its owner: not listed, not found by search,
  not read. For surprises and gifts. A project whose notes are closed is left
  out of the project list too, since its name alone can give it away.
- **Written in the file**: `owner:` and `access:` lines at the top, beside
  `project:` and `was:`. `access` is `read` (default), `edit` or `closed`.
- **Inherited from the folder**: a file that says nothing takes its folder's
  rule, from the folder's main file or its `README.md`. So `99-people/README.md`
  with `access: edit` shares every person file.
- **Only the owner changes who may do what**, through a share tool. A write
  cannot change the `owner:` or `access:` lines unless the writer owns the file.
- **A new file is born with its maker as owner.**
- **Each surface knows who it is** (one configured user per connector).
- **Everything is logged**: every read, search, write, refusal and share, with
  who and which file, kept outside the repository (a read must not make a
  commit).
- **Language**: decide per owner. A file is written in its owner's language; the
  other person's AI writes into it in that language and talks to its user in
  theirs.

## 12. What breaks this, and the mitigations

- **Scale.** Somewhere past 50-100k tokens of index the pattern needs a
  retrieval layer. A personal vault stays far below that for years, and the fix
  is a layer over unchanged files. Nothing written now is wasted.
- **Compounding error.** An AI maintaining its own memory can entrench its own
  mistakes. Mitigations in order of cost: git (every write is a diff and a
  rollback), `log.md`, provenance markers, and the owner's corrections, which
  are the highest-value writes there are.

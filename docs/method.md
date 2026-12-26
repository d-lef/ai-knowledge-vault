# The method

How a personal knowledge vault is organised so that every AI you use shares one
memory, how projects and areas hold everything you do, and why each rule is the
way it is.

## 1. One memory for every AI surface

The problem is not retrieval; it is absence. Every AI conversation starts from
zero, and whatever is learned in it evaporates. The fix is one store that every
surface reads and writes: the phone app, the desktop app, Claude Code, a bot.

- **One working tree.** The vault lives in one place (a server, usually) and
  every surface reaches it through the same tools. Two clones written by two
  AIs diverge within the hour. A git remote keeps an off-site copy; every write
  pushes to it.
- **No AI in the store.** No embeddings, no extraction model. The store is
  markdown and git, so it costs nothing, survives any provider, and behaves the
  same under any model. The intelligence is whichever model is driving.
- **The profile is injected, not fetched.** `projects/me/me.md` goes into every
  conversation, whether or not the model thinks to ask. A model cannot be
  relied on to call a read tool unprompted; a few hundred words of context can.
  The short core of rules for working with you goes in with it (§10).
- **The AI maintains it, during normal conversation.** The owner never "updates
  the system". A preference, a constraint, a conclusion or a correction is
  written down when it is said. Corrections are the most valuable writes.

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

### Store what has no other home; query what has one

Your calendar, mail and bank already hold their own truth, and a copy rots
within a month. Store the interpretation: "two big trips a year" is knowledge,
the 28 October flight is calendar. "The savings target is X and here is why it
is at risk" is knowledge; the line in the budget is the budget's. Store, because
there is no other home: health records, taste, principles, decisions, what a
partner will not tolerate.

## 2. Layout

```
README.md                    what the vault is; where things are
AGENTS.md                    how an AI must write here
.gitignore                   admits only .md files
projects/
  README.md                  how notes files are kept
  me/
    me.md                    your profile. Read first, in every conversation
    taste.md                 standing preferences in books, film, games
    taste-ledger.md          the items consumed, with a schema
    working-with-me.md       the core rules, and which topic file to read when
    mistakes.md              the log of the AI's mistakes
    plan-a-trip.md           topic files: how a kind of work is done
    writing-voice.md  writing-method.md  office-visit.md
  partner/                   the second person's area (shared vault only)
    partner.md               their profile; owner: partner
  people/
    people.md                the people area: how person files are kept
    sam-rivera.md            one file per person
  household.md               an area, shared for editing
  travel.md                  shared travel rules, read as a skill before any trip
  family-documents/          personal data and document numbers, per person
  family-finances/           the plan, the categories, the forecast rules
    family-finances.md  plan.md  categories.md
  health/                    an area with a method and three ledgers
    health.md  method.md  records.md  opinions.md  medications.md
  2027-03-trip-to-lisbon.md  a project
  archive/                   the notes of archived projects
```

- **Only system files sit at the top**: `README.md` and `AGENTS.md`. Everything
  else is the notes of a project or an area, including the files about each
  person who uses the vault.
- **A person's files are their area.** Everything about you (profile, taste,
  work, principles, how you want to be worked with, your skills) sits in
  `projects/me/`. The profile, `me.md`, is the one file every session reads
  first. Other people are an area too: `projects/people/`.
- **No numbers in names.** The object's name orders and identifies a file;
  a number only fixed its place in a listing.
- **What goes in the profile.** Who you are and how to work with you, plus a
  one-line pointer to everything else. It is in every prompt, so it stays
  short. Document numbers, a purchase diary or the details of one trip do not
  belong there; they are read when needed from their own files.
- **No index file and no change log in the vault.** The README says where
  things are, and the read tool's menu lists every file. Git history is the log
  of writes; the server keeps a separate log of reads (§13).

## 3. Projects and areas: PARA on one object

PARA usually means Projects, Areas, Resources, Archive. The vault uses three:
**open loops (projects), areas, archive**, and no Resources.

- **The test for being in the system at all is actionability**: something is
  being done, or kept at a standard, and what is written helps do it, now or
  the next time. What is neither is not archived; it is somewhere else (a
  books folder, a reference library), outside the system.
- **A project and an area are one object, with a status.** A project has an
  end; an area does not (a person, the household, health, money, documents).
  Either can be archived, and an archived area has an end like anything else.
  There is no second mechanism for areas.
- **The object has three things, whatever its status**: its actions (in the
  task system), its notes (in the vault), its files (in a folder on the drive).
  The same name joins all three.
- **The status is a field in the notes' front matter**: `status: open`,
  `status: area` or `status: archived`. If you run a task system, it holds the
  status and the tools keep the field in step with it.
  An archived project's notes also move to `projects/archive/`, out of the way
  of what is live, and move back if it is reopened. Nothing that mentions them
  breaks: the read and write tools find a file by its path on either side of the
  move, and by its old names.
- **The file follows its project's name.** When a project is renamed, its file
  or folder takes the new name and the old one goes on `was:` (below). One name
  everywhere: the task system, the notes, the drive folder.
- **A project is never the child of an area.** They sit at the same level.
  While a project works on an area (fixing a back problem, under health), the
  area's main file carries one line linking to the project, and the project
  links back. The area keeps facts; the project keeps the investigation: the
  hypotheses, the experiments, what was tried. The link stays after the
  project closes.
- **Past rounds stay separate.** Three passport renewals are three archived
  projects, not one running area. What was learned in each is copied into the
  area when it closes.
- **Names.** A project is named for what is being done ("Get back in shape",
  "Renew the passport"). An area is a noun ("Household", "Health"). Trips are
  the one exception: "Trip to Lisbon". A name starts with one capital letter;
  proper names keep theirs. A dated project's file and folder start with the
  year and month it started: `2027-03-trip-to-lisbon.md`.
- **Anything undone is a task, never a line in the notes.** The vault holds
  what is true, the task system what is undone; a project's notes join the two.
- **Where a fact goes.** Ask: *will this still be true when the thing being
  worked on is finished?* Yes: a standing preference, a constraint, a
  conclusion, so it goes in an area. No: a price, a candidate, an order number,
  what was tried on Tuesday, so it goes in the project's notes.
- **Closing a project** sorts its notes once: what outlives it is copied into
  the right area, the status becomes archived, and the notes move to
  `projects/archive/`, still read, searched and written like any others. They
  are the record for next time.

### Notes are joined by their front matter

Every notes file opens with YAML front matter between `---` lines, then its
`# title`. The fields, in this order: `project`, `owner`, `access`, `status`,
`was` (only the ones that apply):

```
---
project: trip-to-lisbon
status: open
was: 2027-03-lisbon-city-break
---

# Trip to Lisbon
```

- `project` is the object's id in your task system, or a short slug if you
  have none. That field is the whole join; no table, no folder convention.
- **One object, one file**: `projects/<name>.md`. An object that needs a second
  file (a ledger, a plan, a skill) becomes a folder whose main file has the
  folder's name, `projects/health/health.md` beside `projects/health/records.md`.
  Every file in the folder carries the same `project`.
- **An area gets notes exactly as a project does**: on the first write.
- The object's name, when you have a task system, is looked up from it at read
  time, not stored.

### `was:` keeps old names working

When a file is renamed or moved, its old names go in its `was` field
(comma-separated). The read and write tools match it, so an AI or a note that
still says the old name reaches the new file. No stub file, no pointer file,
no redirect: one line in the file itself.

### A project's cost (optional)

If you track spending, a project's plan is a `## Budget` table in its notes,
one row per thing to pay for (item, date, category, plan, status). What was
actually spent is never typed into it: each payment in your bank or budget
ledger is attached to one project by its id, and the fact is read from the
ledger every time.

## 4. Files live on the drive, never in the vault

**The vault is markdown only.** Its `.gitignore` admits nothing but `.md` files
(and itself), so a photo or a PDF cannot be committed by accident.

- **Photos, scans and PDFs live on a cloud drive, in the folder of the object
  they belong to**: `1 - Open loops/<project>`, `2 - Areas/<area>`,
  `3 - Archive/<object>`. The folder has the same name as the object.
- **A folder is created on the first file, never with the object.** Most
  projects never need one.
- **The folder follows the object.** Archiving a project moves its folder to
  the archive under the same name; an area losing its end gets its folder moved
  back. An archived area keeps its plain name, with no date added. A folder
  never creates an object.
- **A file is named for what it is**: `YYYY-MM-DD Source – What`.
- **The note is what gets read.** When an AI handles a file, it writes into the
  object's notes what the file is, what in it matters, and where it is, while
  the context is fresh. Nobody opens a PDF later to learn what it says.
- **A confirmation that arrived by email stays an email.** The notes say what
  it confirms, in the words that matter, with a link to the message. Only what
  must be shown or shared (a boarding pass, a policy, a contract) goes to the
  object's folder.

## 5. Provenance: who said it, and when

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
- **Domain first, subject inside.** Retrieval is by topic, so the file is the
  topic and the person is a heading inside it. Facts shared by two people go
  under `## Shared`, `## Me`, `## Them`, `## Unresolved`. Merging everything
  into "we" destroys the entries that do the work. A parked argument is not a
  consensus.
- **Trust tiers.** In health, a lab result outranks a doctor's remark, which
  outranks an internet diet. *(inferred)* never outranks either.
- **Nothing derivable is stored.** No ages, no counts, no status that can be
  computed. A birthday is `date_of_birth:`; the read tool renders the age on
  the way out, and a `date_of_death` switches it to "died …, aged …". A derived
  value must know when deriving it is wrong.

## 6. Ledgers: items with a schema

Some topics split in two: a prose file of **rules** and a companion file of
**items**. Taste is the classic one: `taste.md` says what you like and why;
`taste-ledger.md` lists every book, film and game with a verdict.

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
  heading); each entry is a `##` heading under it, followed by `key: value`
  lines. `*` marks a required field; listed values are the only ones allowed; a
  bare field is free text; a field the block does not name is refused. A
  rejected write comes back with the allowed values, so the model is corrected
  by the file instead of believed.
- **The schema lives in the file, not in the tool.** The tool knows no field of
  any ledger. A new ledger is a new file with its own block.
- **Only entries a write adds or changes are checked**, so one old bad entry
  does not block every later write.
- **An enum, not a score.** A 1-10 score carries almost no information next to a
  sentence of *why*, and an uncalibrated scale drifts. The *why* is the payload.
- **The test for a new field or value: does the output differ?** A distinction
  can be true and still not worth a field. What earns one is a different
  recommendation, not a different feeling.

## 7. People

People are an area, `projects/people/`: its main file `people.md` says how
person files are kept, and each person has one file beside it. Family,
friends, colleagues, your barber: anyone you need to remember something about.

- A person file carries `project: people` in its front matter, then `# <the name you use for
  them>` and **one line saying who they are to you**. That line is what the
  list of people shows, so an AI knows who exists without opening every file.
- Every other fact (email, phone, address, what they like) is a bullet in their
  file, marked *(proxy)*.
- A birthday is `date_of_birth: YYYY-MM-DD`, never an age (§5).
- A group is a section in `people.md` listing members by name; their details
  stay in their own files.
- The people who use the vault are not here: each has an area of their own.

## 8. Reads never dead-end

- A read with no arguments returns the menu: every readable file, one line per
  person, the open projects and areas, and each folder's rules.
- A read of a name that does not exist returns that same menu, with a near
  match if there is exactly one. A name on a `was:` line finds its file.
- Search returns the best sections with their heading paths, then pointers to
  the rest, within a fixed budget. It is keyword search (with ranking by rarity
  and matching across scripts), never embeddings.
- A folder says how its files are kept in its main file or its `README.md`,
  shown with the list and with any refusal. The rules for an area live in the
  area, so every surface sees them, not just one agent's instructions.

## 9. Writing

- **Small, dense, well titled.** Retrieval happens by reading; a good heading is
  worth more than a good index.
- **A new file opens with its front matter and its title**, `# <name>`. The
  tool writes the front matter and refuses a file with no title.
- **Append inside the existing section** on a topic rather than starting a
  second one. A second section on a topic the file already covers is the most
  common mistake. **Two sections with the same heading are refused**: the tool
  could no longer tell them apart, so later entries land in the wrong one. A
  dated log is where it happens, when two surfaces each open the same day.
- **One fact per line** where facts are listed; prose where reasoning matters.
- **Record the fact, not the correction.** If the owner misremembers, write the
  right fact and move on.
- **Do not write**: the conversation itself, a summary of what the AI just said,
  anything undone, or copies of data that lives elsewhere (calendar, mail, bank).
- **Every write is a commit** whose author is the surface that made it
  (`claude-app`, `claude-code`, `bot`), so "who writes best?" can be answered
  from the history.
- **With a server running, every surface writes through its tools**, never
  straight into the files. A line appended by hand on the server is not checked,
  not logged, not committed and not pushed; ours sat there unnoticed until a
  nightly check found it.

## 10. How the AI works with you: a short core, and topic files

Rules for working with you pile up fast, and a model that is handed all of them
in every conversation follows none of them well. So they live in two layers:

- **The core**, in `working-with-me.md`: the few rules that apply to every
  reply (the language, how long, what to do without asking, what always to ask
  about). It is loaded whole into every session, beside the profile, and again
  after a long session is compacted. It stays short: a rule earns its place only
  if every conversation needs it.
- **Topic files**, one per kind of work (writing as you, planning a trip, your
  inbox, your calendar), read in full **before** that work and not otherwise.
  The core's last rule lists them, each with when to read it.

These are files in your own area, not a skill inside one assistant, which only
that assistant sees.

- One file per kind of work, in `projects/me/` (`plan-a-trip.md`,
  `writing-voice.md`).
- A skill both people follow (how you travel together) can live in a shared
  area's notes as a "How to …" section instead.
- **A rule agreed in a chat is written down in the same turn**, into the core
  or the topic file it belongs to, with its date. A rule that lives only in one
  chat, or in a session's private memory, is lost by the next one.

### The mistakes log

**Every AI mistake gets one line, in the turn it comes up**, whether the owner
points it out or the AI notices it: the date, what went wrong, what should have
happened, and the rule it broke or the root cause.

- **What counts as a mistake**: an agreed rule or commitment that was not kept
  when it was needed. A judgement that turns out wrong (a forecast, a guess at a
  cause) is not one; correct the notes and move on. Without this line the log
  fills with noise.
- **Fixing the case does not replace the line.** The log is read back together,
  now and then, to find the cause several lines share and change the system: a
  check in a tool, a clearer rule, a rule moved to where it is actually read.
- It is one file every session knows about: `projects/me/mistakes.md`.

## 11. Health: an area with a method and ledgers

Health is the area where a confident wrong answer costs most, so it gets a
procedure as well as facts.

- **`method.md`**: how any AI must reason about the owner's health. The owner's
  own rules first; the record before the answer; protocols for a new symptom,
  for re-evaluating a diagnosis, for reading a lab result; a challenger pass
  before any substantive conclusion; how to weigh sources; alarm features that
  reorder the differential and the tests; how to communicate. Every AI reads it before reasoning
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
  linked from the area's main file.
- **The papers live on the drive**, in the health area's folder; the record
  says where (`file:`) and how its values were checked (`verified:`).
- In a shared vault each person has a health area of their own.

## 12. Two people, one vault, with owners

The point of sharing is that both people's AIs see the family context and the
shared projects. The rule is the one every file system has:

- **Every file has an owner. Everyone reads and writes, unless the owner
  closed the file to writing or entirely.** A shared family vault is better
  open by default: every write is a commit and can be reverted, while a write
  the AI was refused is a fact lost or filed in the wrong place.
- **A closed file** is seen only by its owner: not listed, not found by search,
  not read. For surprises and gifts. A project whose notes are closed is left
  out of the project list too, since its name alone can give it away.
- **Written in the file**: `owner` and `access` in its front matter, beside
  `project` and `status`. `access` is `edit` (the default, so usually absent),
  `read` (only the owner writes) or `closed`.

  ```
  ---
  project: partner
  owner: partner
  status: area
  ---

  # Alex
  ```

- **A file without these lines takes its folder main file's rule**, else the
  folder's `README.md`, walking up to the root; else the vault's default owner
  and `edit`. So `projects/partner/partner.md` with `owner: partner` makes
  every file in that folder the partner's, and one main file with `access: read`
  keeps its whole folder for the owner to write.
- **Only the owner changes who may do what**, through a share tool, for a whole
  project at once: every file of it gets the same access. A write
  cannot change `owner` or `access` unless the writer owns the file.
- **A new file is born with its maker as owner.**
- **Each surface knows who it is**: one configured user per connector.
- **Language**: a file is written in its owner's language; the other person's
  AI writes into it in that language and talks to its user in theirs.

## 13. Every read and write is logged

- **Writes**: git. Every write is a commit, authored by the surface (and the
  user, in a shared vault), pushed to a private remote.
- **Reads**: the server appends one line per read, search, write, refusal and
  share to an access log **outside** the repository (a read must not make a
  commit): when, who, which file, which operation. Never the content.
- Together they answer "which AI read my health file last week?" and "who
  wrote this line?" without a log file inside the vault.

## 14. What breaks this, and the mitigations

- **Scale.** Somewhere past 50-100k tokens of index the pattern needs a
  retrieval layer. A personal vault stays far below that for years, and the fix
  is a layer over unchanged files. Nothing written now is wasted.
- **Compounding error.** An AI maintaining its own memory can entrench its own
  mistakes. Mitigations in order of cost: git (every write is a diff and a
  rollback), commit messages that say what and why, provenance markers, and the
  owner's corrections, which are the highest-value writes there are.

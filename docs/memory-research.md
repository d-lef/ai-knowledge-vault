# Memory research: why plain markdown in git

How this vault came to store an AI's memory of a person as a private git repository
of markdown files, which approaches were weighed against it, and what was added
on top of the pattern it borrows. It is the reasoning behind
[method.md](method.md), kept so the decision is not reopened on feel.

## 1. The problem

Every conversation with an AI starts from zero. You explain again where you
live, who your partner is, what you already read, what your doctor said, why the
savings target is at risk. The AI then reasons well, and the reasoning is gone
when the chat ends.

This is not a retrieval problem; it is an absence. Before the vault, the owner's
existing "AI memory" (an agent-memory framework wired into a bot) had collected
13 rows in seven months, two thirds of them phone numbers. Its episode summaries
re-summarised the same stale week for months; its auto-built graph produced
edges nobody ever read. Notes apps held plenty of text, but almost nothing about
the person: across hundreds of notes and conversations, a named film or book
appeared once.

Three failures of that memory set the bar:

1. **It did not fire.** Memory that depends on a separate extraction step, or
   on the user maintaining it, stays empty.
2. **It rotted silently.** Generated summaries and graphs drifted and nobody
   could see or fix them.
3. **It was unreachable.** Locked to one provider and one surface; the phone app
   and the coding assistant could not read it.

## 2. Requirements

What any design had to meet:

- **R1. Session- and device-agnostic.** The same memory from the phone app, the
  desktop app, a coding assistant and a chat bot. A new session needs no
  re-briefing.
- **R2. Free to run.** No per-write API spend, no embedding bill, no
  dependency on one model provider.
- **R3. The AI writes it, during normal conversation.** Nobody maintains a
  system of record for its own sake, and it cannot be backfilled in one sitting.
- **R4. Everything about the person.** Identity, documents, health, money,
  people, taste and the reasons behind it.
- **R5. Decision-making, not lookup.** Principles, decisions and their
  reasoning, not only facts.
- **R6. Data already has homes.** Calendar, mail and the bank keep their own
  truth; lab results and taste have no home at all.
- **R7. Survives the server dying.** It runs on a small home server.
- **R8. Attached to projects.** The scans and the "note for future me" of each
  piece of life admin.
- **R9. Subject and provenance.** "Us" versus "me" versus "my partner" versus
  "unresolved"; a fact my partner stated is not one I reported about them.
- **R10. Trust tiers.** A diet article must not carry the weight of a lab result.

## 3. The options compared

### 3.1 Vector store / RAG (Chroma, Qdrant and the like): rejected

Chunks of text, embedded, retrieved by similarity.

- **Cannot express negation or enumeration.** "What have I *not* read?" is
  structurally unanswerable by similarity search, and it is the first question a
  recommender must answer.
- Embeddings cost money and pin the memory to one provider (R2).
- Opaque: not readable, editable or diffable. Orphaned vector stores from
  earlier experiments were already lying around as evidence.

**Kept** as a possible *index* over the files later; never the source of truth.

### 3.2 Temporal knowledge graph (Zep/Graphiti, Cognee): idea adopted, software rejected

Every fact as an edge with **valid time** (when it was true) and **transaction
time** (when it was learned); a contradiction invalidates the old edge instead
of overwriting it.

The model is right: a residence permit number changes on renewal, a budget
ceiling doubles in an afternoon, "we don't like beach holidays" has a date it
became true. The software is wrong for a personal memory: an LLM extraction
pass on every write (R2), the useful half moving to SaaS, and auto-extracted
graphs produce junk at the scale of one life.

**Adopted** as two inline markers instead of a graph database: `as_of` on each
fact, and *supersede, never overwrite* (the old line is struck through and
kept). See [method.md §5](method.md).

### 3.3 Agent-memory frameworks (mem0, Letta/MemGPT): rejected

Libraries that extract "memories" from conversations into their own store.

Opaque, provider-locked, unreachable from the Claude apps (R1 fails outright),
and in practice inert: this is the design that produced 13 rows in seven months.
Removed entirely.

### 3.4 Multi-model database with pre-compiled structure: thesis adopted, store rejected

Systems that compile entities, typed relations, context and embedding
coordinates into one traversable binary structure, entered by a vector hit and
then walked.

The thesis is the same as the LLM wiki's: **compile structure ahead of time; do
not search raw text at query time.** At the scale of millions of code symbols
you need a binary store. For a life of a few thousand facts, *a markdown page
with typed header lines and links is the same structure*, with none of the
machinery. Rejected because the store is opaque (no diffing, no hand editing),
built for codebase scale, and too heavy for a small server.

**Worth revisiting** as a retrieval layer over the same files if the scaling
wall (§6) is ever reached.

### 3.5 Ecosystem-native (iCloud, Google): conclusion rejected, requirements adopted

The argument that personal context should live in the ecosystem you already use,
because a local folder of markdown "isn't on my phone".

The phone requirement is real and adopted (a remote MCP server answers it). The
conclusion is not: a cloud drive is exactly where unmaintained folders already
rot. The problem was never storage; it is that nothing maintains it. Its list of
requirements was adopted wholesale and shows in R1-R10.

### 3.6 A relational database as the spine: rejected

Proposed first, and wrong. Most of what must be kept is prose no schema holds:
how the person thinks, why a decision went the way it did, what a partner will
and will not tolerate on a trip. A table cannot hold it, and a person cannot
read it or dictate corrections to it.

**Kept in a narrow role**: a ledger past about 500 entries may get an index
built beside it, which can be deleted and rebuilt from the markdown.

## 4. What was chosen, and why

**An AI-maintained repository of plain markdown in git, following the LLM wiki
pattern** described by Andrej Karpathy (April 2026), with related work in Basic
Memory and similar personal systems.

The pattern has three layers:

| Layer | In this vault | Rule |
|---|---|---|
| Sources | documents on the drive, chat transcripts, mail | immutable, never edited |
| Wiki | the notes files under `projects/` | the AI maintains them |
| Schema | `AGENTS.md` | how the AI must write |

The value is not the search layer. It is the **maintenance loop**: the AI
merging, de-duplicating, flagging contradictions and superseding stale facts by
rules written in `AGENTS.md`, during ordinary conversation (R3).

Why it meets the requirements:

- **Every surface can read it** (R1): Claude Code reads files; the apps reach it
  through a remote MCP server with two tools.
- **No AI in the store** (R2): files, plus at most a keyword index. It costs
  nothing and behaves the same under any model; the intelligence is whichever
  model is driving.
- **Git is the safety net** (R7, and compounding error): every write is a diff
  with an author and a rollback; a mirror on a git host survives the server.
- **Readable and editable by hand**, and it opens as an Obsidian vault for free.
- **All areas in one repository**: the value is cross-domain reasoning (a
  health cost only means something next to the budget).
- **Nothing written is wasted** under any successor: a retrieval layer can be
  added over unchanged files.

## 5. Our additions to the pattern

The plain wiki is the base. Real use added these, each because something failed
without it.

- **Ledgers that work as tables.** Lists of items (books read, lab results,
  medications) are markdown files with an entry shape and a fenced `schema`
  block: `*` required, listed values the only ones allowed, unnamed fields
  refused. **The write tool enforces it**; the schema lives in the file, so the
  tool knows no field of any ledger. Added after a session wrote four times
  from a verdict scale it remembered wrongly; "read the file first" in the tool
  description had not stopped it. A rule a model can skip is not a guard.
  Rules and items are split: `taste.md` holds standing preferences, the ledger
  holds items, and one watched film is never a preference.
- **Values are categories, not scores.** A verdict is one of a few named values
  (`loved`, `mixed`, `waste`, `dropped`, `queued` …) with a `why`; a value earns
  its place only if the recommendation itself differs. A 1-10 score was
  rejected: it carries almost no information next to the `why`, and an
  uncalibrated scale drifts.
- **Provenance and dates on every fact.** `direct` (the person said it),
  `proxy` (they said it about someone else: check with them), `inferred` (an AI
  concluded it), `document` (from a paper, saying which); each with `as_of`. Old
  facts are struck through, never deleted. Shared facts keep `Shared / Me /
  Them / Unresolved` headings, because merging into "we" destroys the
  disagreements, and the disagreements are the useful part.
- **Reads never dead-end.** A miss returns the menu of everything there is;
  search returns the best sections whole with their heading paths, within a
  size budget, then pointers to the rest. Keyword ranking (BM25) over leaf
  sections, matching across scripts for a bilingual vault. No embeddings.
- **Nothing derived is stored.** A person file stores `date_of_birth`; the read
  tool renders the age and days to the birthday, and a `date_of_death` switches
  it off. The model never does date arithmetic, and there is no stored age to
  go stale. The same for counts and statuses that can be computed, and for the
  family's year-end forecast, which code computes once for every AI to quote.
- **Store what has no other home; query what has one.** The calendar, mail and
  the bank keep their own truth and are queried. The vault keeps conclusions
  ("two big trips a year"), and what has no home at all (lab results, taste).
- **One memory for every surface.** One profile read first by every surface,
  one copy of every rule. A skill (how to write as me, how to plan a trip) is a
  file in the person's area, not a setting in one assistant, so every surface
  follows the same one.
- **Owners and access for a shared vault.** Two people, one repository: every
  file has an `owner`; everyone reads, the owner writes, `access: edit` shares
  a file for writing, `access: closed` hides it (a gift list). A file without
  these fields takes its folder's rule. Each person's AI talks to them in their
  language and writes each file in its owner's. Every read and write is logged.
  Separate repositories per person were tried first and dropped: the point is
  that both AIs see the family's shared context.
- **Notes joined to a task system.** Every file's front matter names its `project`;
  a project and an area are one kind of object (an area is a project with no
  end). The notes hold what is true; the task system holds what is undone,
  never lines in the notes. Status is a field, not a folder, and a renamed file
  keeps its old names in a `was` field so nothing that points at it breaks.
- **Instructions live with the data.** A ledger carries its own entry shape and
  schema; a folder says how its files are kept in its main file. Every surface
  sees them, not only the one bot whose prompt held them.
- **Files stay on the drive.** Scans and PDFs live in the object's drive
  folder; the vault is markdown only, enforced by its `.gitignore`.

## 6. What could break it

- **The scaling wall.** The pattern degrades somewhere around 50-100k tokens of
  index, or near a thousand files. A life is a few dozen files for a long time.
  The fix, when needed, is a retrieval layer over unchanged files.
- **Compounding error.** An AI maintaining its own memory can entrench its own
  mistakes. Git (every write a diff and a rollback), the provenance markers, and
  promoting a preference to a rule only on the person's word are the defences.

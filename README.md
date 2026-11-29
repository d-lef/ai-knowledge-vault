# LifeOS starter

**One memory for every AI you use.**

You talk to Claude on your phone, in the desktop app, in Claude Code, maybe to a
bot in Telegram. Each one starts every conversation knowing nothing about you.
You explain again where you live, who your partner is, what you already read,
what your doctor said last month. The AI reasons well, and the reasoning is
gone when the chat ends.

LifeOS fixes that with something very plain: **a private git repository of
markdown files that every AI reads before it answers and writes to when it
learns something durable.** The goal is simple to say: *my AI should know
everything about me, in any chat, on any device.*

This repository is a starter kit: the method, an empty vault you can copy, a
description of the two tools that connect an AI to it, and one working MCP
server (Telegram) that shows how a LifeOS-connected tool is built.

## The method in plain words

- **The vault is plain files.** Markdown in a git repository. No database, no
  embeddings, no AI inside the store. You can read it, edit it by hand, diff
  it, and open it in Obsidian. Every write is a commit, so every mistake can be
  rolled back.
- **The AI maintains it, during normal conversation.** You never "update your
  system". When you state a preference, correct the AI, or reach a conclusion,
  the AI writes it down. Corrections are the most valuable writes.
- **One file is read first, always.** Your profile, `projects/me/me.md`, says
  who you are and how to work with you, in a few hundred words. Every surface
  loads it into every conversation. Everything else is read when needed.
- **Everything is a project or an area** (PARA, simplified: open loops, areas,
  archive). A project has an end; an area is the same object with no end (you,
  the household, health, money). The status is a `state:` line, not a folder.
  Every notes file sits under `projects/` and opens with a `project:` line that
  joins it to its object. Only `README.md` and `AGENTS.md` sit at the top.
- **Old names keep working.** A renamed file lists its old names on a `was:`
  line, and the tools find it by them. No stub files.
- **You are an area too.** Your profile, taste, work and skills sit in
  `projects/me/`; a partner sharing the vault has their own folder.
- **People are an area**, `projects/people/`, one file each. Birthdays are
  stored as `date_of_birth:`; ages are computed when the file is read, never
  stored. Nothing that can be derived is stored.
- **Facts carry their provenance.** *(direct)* is what you said; *(inferred)* is
  what an AI concluded; each with an `as_of` date. Old facts are struck through,
  never deleted, because how a fact changed is often the useful part.
- **Lists of items are ledgers with a schema.** Books read, lab results,
  medications: a markdown file with a fenced `schema` block that the write tool
  enforces, so an AI cannot invent a field or a value.
- **Reads never dead-end.** A miss returns the menu of everything there is, so
  the AI picks the right file instead of giving up.
- **Skills are files in your area.** "How to write as me", "how to plan a
  trip", "how to prepare an office visit": checklists in `projects/me/`, listed in `working-with-me.md`, that any
  AI loads before that kind of task.
- **Health is an area with a method.** A file that tells the AI how to reason
  about your health (protocols, a challenger pass, red flags), and three
  ledgers: what was measured, what doctors concluded, what you took.
- **Files live on your drive, not in the vault.** Photos and PDFs go in the
  object's folder on a cloud drive; the vault is markdown only (its
  `.gitignore` admits nothing else), and the notes say what each file is.
- **Two people can share one vault.** Every file has an owner (`owner:` line).
  Everyone reads everything; the owner writes; the other person writes only
  where it is shared for editing (`access: edit`); a closed file (a gift list)
  is seen only by its owner. A file without these lines takes its folder's rule.
- **Every read and write is logged.** Writes are git commits authored by the
  surface; reads go to an access log kept outside the repository.

The full method is in [docs/method.md](docs/method.md); what it is used for
day to day (health, documents and forms, office visits, family finances,
writing as you, recommendations, trips, a shared household) is in
[docs/use-cases.md](docs/use-cases.md); why plain markdown and not a vector
store, a graph or an agent-memory framework is in
[docs/memory-research.md](docs/memory-research.md).

## What is in this repository

| Path | What it is |
|---|---|
| [docs/method.md](docs/method.md) | The methodology, in full |
| [docs/use-cases.md](docs/use-cases.md) | Eight use cases, each with its problem, its files and its method |
| [docs/memory-research.md](docs/memory-research.md) | The agent-memory approaches considered, and why this design was chosen |
| [docs/server.md](docs/server.md) | The contract of the knowledge tools (`knowledge_read`, `knowledge_write`, `knowledge_share`), so you can implement a server |
| [vault-template/](vault-template/) | An empty vault to copy: `AGENTS.md`, your area (profile, taste and its ledger, skills: writing as you, planning a trip, an office visit), a partner's area, people, shared areas (household, travel, family documents, family finances), a health area with its method and three ledgers, an example project. Fictional data only |
| [tools/telegram-mcp/](tools/telegram-mcp/) | A remote MCP server that gives Claude your own Telegram account, built to sit beside a LifeOS vault |

### Tools

Standalone tools, each with its own README and tests ([tools/README.md](tools/README.md) lists what comes later):

- [tools/telegram-mcp/](tools/telegram-mcp/) — Claude on your own Telegram account, as a remote MCP server.
- [tools/finance-engine/](tools/finance-engine/) — family finance on Zenmoney: the plan as markdown, one deterministic year-end forecast, can-we-afford, budget months.
- [tools/games-catalogue/](tools/games-catalogue/) — every game on the UK PlayStation Store and Steam with reviews, tags, Steam Deck status and tonight's prices.

A standalone knowledge MCP server is planned. The original one is part of a
larger personal system (it also serves a task manager), so this first version
describes its contract instead of shipping it.

## Quick start (about 30 minutes)

### 1. Create your vault (5 minutes)

```bash
cp -r vault-template ~/lifeos-vault
cd ~/lifeos-vault
git init && git add -A && git commit -m "Start my vault"
```

Push it to a **private** repository (GitHub, GitLab, your own server). It will
hold personal data, possibly document numbers and health records. Never make
it public.

### 2. Connect it to Claude (15 minutes)

Pick the simplest route that covers the surfaces you use:

- **Claude Code only.** Open the vault folder in Claude Code, or add a line to
  your global `CLAUDE.md`: "My knowledge vault is at `~/lifeos-vault`. Read
  `projects/me/me.md` and `AGENTS.md` at the start of every session; follow
  `AGENTS.md` when writing; commit after every write." Claude Code can read and
  write the files directly.
- **Claude Desktop, on one machine.** Add a filesystem MCP server pointed at the
  vault folder, and put the same instruction in a Project's instructions.
- **Every surface, phone included.** Run a remote MCP server that implements
  [docs/server.md](docs/server.md) in front of the vault, on an always-on box,
  behind HTTPS with OAuth. Add it in claude.ai → Settings → Connectors. This is
  what the original setup does; it is the route that makes "any chat, any
  device" true.

### 3. The first conversation (10 minutes)

Start a new chat with the vault connected and say something like:

> Read AGENTS.md and projects/me/me.md in my vault. Then interview me to fill
> in my profile: who I am, where I live, my languages, my household, how I like
> to be worked with. Ask a few questions at a time. Write each answer as you
> go, marked *(direct)* with today's date. Keep the profile short; anything
> long goes in its own file in projects/me/ with a pointer from the profile.

If you keep the vault alone, delete `projects/partner/`. Then add one person
to `projects/people/`, and tell it three books or films you
loved and one you regret. Open a new chat the next day and ask for a
recommendation. That is the moment it clicks.

## Principles behind the choices

- **Simple over complete.** A field earns its place only when it changes what
  the AI does. Most proposed fields do not.
- **Store what has no other home; query what has one.** Your calendar, mail and
  bank already have their own truth. Store the conclusions ("two big trips a
  year"), not copies of their data.
- **The tool enforces, the file declares.** A rule a model can skip is not a
  guard. Schemas live in the file, and the write tool rejects what breaks them.
- **The intelligence is whichever model is driving.** The store has no AI, so
  it costs nothing and behaves the same under any model.

## License

MIT. See [LICENSE](LICENSE).

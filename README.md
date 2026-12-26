# AI knowledge vault

**A knowledge container with no interface.** You never open an app, make a
page, tag a note or reorganise a folder. You talk to your AI, and it files what
you tell it, finds it when it's needed and keeps it current.

It started from one idea: **my AI should know everything about me.** That is the whole philosophy. It lets me do things faster and stop spending time on what a human shouldn't have to do, like remembering numbers or dates.

## The problem

Every AI starts from zero. Claude on the phone, in the desktop app, in Claude
Code and in a Telegram bot each began every conversation knowing nothing about
me. I kept explaining where I live, what I'd already read, what my doctor said
last month. The reasoning was good, and it was gone when the chat ended.

Note apps were meant to solve the remembering, but they make you do the filing.
Notion, Obsidian and Google Docs all want you to pick a page, a folder or a tag
and to tidy it all later. I never kept up with that, and I don't know many
people who do.

## What it gives you

- No interface. You talk; the AI files, finds and tidies.
- No manual upkeep. You can open any file, you just never have to.
- Plain files you own: markdown in a private git repository, no vendor and no
  database.
- One memory for every AI and every device: the phone, the desktop, Claude
  Code, a bot.
- Shareable with a partner: one vault, every file with an owner, and a gift
  list only its owner can see.
- Nothing is lost. Every change is a git commit, and an outdated fact is struck
  through rather than deleted.

It replaces Notion, Obsidian, Google Docs and the hours they ask for, for any
kind of knowledge, not just notes about yourself.

## Before and after

Filling in a form. Before: you find your passport and type its number, dates
and your address into yet another visa form. After: "fill this in for both of
us", and the AI does it in the browser from your documents file.

A doctor who remembers. Before: every new doctor and every new chat hears your
history from scratch, from memory. After: an AI that knows every lab result and
what each doctor concluded, and says which is a measurement and which is an
opinion.

One number for money. Before: a budget app, a spreadsheet and two chats give
three different year-end figures. After: one forecast, computed by code from
your plan and your bank, and every AI quotes the same one.

## What this repository is

This is my own working setup, shared as it is. Some of it fits my life only:
Telegram is where I talk to people, Zenmoney is where our family budget lives,
and the games catalogue is how my partner and I pick what to play. Those tools
are examples of what you can connect to the memory, not parts you need. Take
what fits, leave the rest, and build your own. The method is the part that
carries over, and I hope it makes someone's life a bit easier, the way it did
mine.

## How it works

- **The vault is plain markdown in git.** No database, no embeddings, no AI
  inside the store. Every write is a commit, so every mistake can be rolled
  back.
- **The AI keeps it during normal conversation.** When you state a preference,
  correct the AI or reach a conclusion, it writes it down. Corrections are the
  most valuable writes.
- **Two short files are read first, always**: your profile, `projects/me/me.md`,
  and the core rules for working with you, `projects/me/working-with-me.md`.
  Everything else is read when needed, and a read that misses returns the list
  of everything there is, so the AI never gives up.
- **Facts carry where they came from and when**: what you said, what an AI
  concluded, each with a date.
- **Lists are tables the AI can't break.** Books read, lab results,
  medications: each file declares its fields, and the write tool refuses an
  entry that doesn't fit.
- **Rules for each kind of work are files too.** "How to write as me", "how to
  plan a trip": any AI reads the file before that kind of task, and only then,
  so every surface follows the same rules and none is buried under all of them.
- **The AI's mistakes are logged.** One line each, read back together now and
  then to fix the cause rather than the case.
- **Photos and scans live on your drive.** The vault is text only; the notes
  say what each file is and what in it matters.

The full method is in [docs/method.md](docs/method.md): projects and areas,
file headers and owners, ledgers and their schemas, and the rest. What it's
used for day to day is in [docs/use-cases.md](docs/use-cases.md). Why plain
markdown and not a vector store, a knowledge graph or an agent-memory
framework is in [docs/memory-research.md](docs/memory-research.md).

## What is in this repository

| Path | What it is |
|---|---|
| [docs/method.md](docs/method.md) | The methodology, in full |
| [docs/use-cases.md](docs/use-cases.md) | Eight use cases, each with its problem, its files and its method |
| [docs/memory-research.md](docs/memory-research.md) | The agent-memory approaches considered, and why this design was chosen |
| [docs/server.md](docs/server.md) | The contract of the knowledge tools (`knowledge_read`, `knowledge_write`, `knowledge_share`), so you can implement a server |
| [vault-template/](vault-template/) | An empty vault to copy: `AGENTS.md`, your area (profile, the core rules for working with you, a mistakes log, taste and its ledger, topic files: writing as you, planning a trip, an office visit), a partner's area, people, shared areas (household, travel, family documents, family finances), a health area with its method and three ledgers, an example project. Fictional data only |
| [tools/](tools/README.md) | Four standalone tools to connect beside the vault: Telegram, family finance, a games catalogue, family photos |

### Tools

Standalone tools, each with its own README and tests ([tools/README.md](tools/README.md) lists what comes later):

- [tools/telegram-mcp/](tools/telegram-mcp/) — Claude on your own Telegram account, as a remote MCP server: read, search, send, groups, and files out of a chat at full size, to a link or straight into your Google Drive.
- [tools/finance-engine/](tools/finance-engine/) — family finance on Zenmoney: the plan as markdown, one deterministic year-end forecast, can-we-afford, budget months.
- [tools/games-catalogue/](tools/games-catalogue/) — every game on the UK PlayStation Store and Steam with reviews, tags, Steam Deck status and tonight's prices.
- [tools/immich-photos/](tools/immich-photos/) — your family photo library ([Immich](https://immich.app)) in Claude, read-only: search by meaning, people, places and dates, and full-resolution photos in the chat.

A standalone knowledge MCP server is planned. The original one is part of a
larger personal system (it also serves a task manager), so this first version
describes its contract instead of shipping it.

## Quick start (about 30 minutes)

### 1. Create your vault (5 minutes)

```bash
git clone https://github.com/d-lef/ai-knowledge-vault.git
cp -r ai-knowledge-vault/vault-template ~/knowledge-vault
cd ~/knowledge-vault
git init && git add -A && git commit -m "Start my vault"
```

Push it to a **private** repository (GitHub, GitLab, your own server). It will
hold personal data, possibly document numbers and health records. Never make
it public.

### 2. Connect it to Claude (15 minutes)

Pick the simplest route that covers the surfaces you use:

- **Claude Code only.** Open the vault folder in Claude Code, or add a line to
  your global `CLAUDE.md`: "My knowledge vault is at `~/knowledge-vault`. Read
  `projects/me/me.md`, `projects/me/working-with-me.md` and `AGENTS.md` at the
  start of every session; follow `AGENTS.md` when writing; commit after every
  write." Claude Code can read and
  write the files directly.
- **Claude Desktop, on one machine.** Add a filesystem MCP server pointed at the
  vault folder, and put the same instruction in a Project's instructions.
- **Every surface, phone included.** Run a remote MCP server that implements
  [docs/server.md](docs/server.md) in front of the vault, on an always-on box,
  behind HTTPS with OAuth. Add it in claude.ai → Settings → Connectors. This is
  what the original setup does; it is the route that makes "any chat, any
  device" true. The server itself is not in this repository: you build it from
  the contract, with Claude Code for example, so it takes longer than the rest of
  this list.

### 3. The first conversation (10 minutes)

Start a new chat with the vault connected and say something like:

> Read AGENTS.md, projects/me/me.md and projects/me/working-with-me.md in my
> vault. Then interview me to fill in my profile (who I am, where I live, my
> languages, my household) and the core rules for working with me. Ask a few
> questions at a time. Write each answer as you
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

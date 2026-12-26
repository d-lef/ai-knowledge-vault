# The knowledge server: tool contract

This describes the tools an AI uses to reach a knowledge vault, precisely enough
to implement them. The original server is part of a larger personal system and
is not published yet; **a standalone server is planned.** Until then, Claude
Code can work on the files directly (see the README's quick start), and anyone
can build a server from this contract.

The design rule behind it: **few tools, acting on paths, never dead-ending.** A
tool per area, or a separate search tool, makes the model guess which to call.

## Transport and access

- An MCP server over streamable HTTP, behind HTTPS.
- **OAuth 2.1 with dynamic client registration**, because that is what Claude's
  remote connectors require. The MCP Python SDK implements the routes; the
  server supplies a provider and a login page. One passphrase per user is
  enough identity for a personal server, but some gate is not optional: the
  vault may hold document numbers and health records.
- Persist registered clients and tokens to disk, or every restart disconnects
  the phone. Long-lived access tokens (for example 90 days) save re-authorising
  on a phone.
- Behind a reverse proxy, name the public host in the SDK's transport security
  settings (`allowed_hosts`). Otherwise every request fails with `421 Invalid
  Host header` right after a successful OAuth handshake.
- Each connector is configured with one **user** (for a shared vault) and
  reports a **surface** name (`claude-app`, `claude-code`, `bot`) used as the
  git author of its writes.

## The vault on disk

- One git working tree, markdown only (its `.gitignore` admits only `.md`).
  Every write commits with the surface (and user, if not the default owner) as
  author, and pushes to a private remote. Git history is the log of writes;
  there is no log file inside the vault.
- An access log (JSON lines, **outside** the repository) gets one line per read,
  search, write, refusal and share: time, user, operation, file. Never content.
- Old names: a file's `was:` line lists the names it had. Every lookup by path
  (read, write, share, and any code that opens a file by name) resolves through
  it, so renaming a file never needs a stub.
- Archived projects: their notes live in `projects/archive/`. When the task
  system archives, reopens or renames a project, the server moves or renames its
  file or folder, rewrites `status`, and puts the old path on `was:`. A path
  asked for on either side (`projects/<name>` or `projects/archive/<name>`)
  finds the file.
- A commit made by hand in the server's working tree is not pushed by the tools.
  A small `post-commit` hook that pushes anything not authored by the tools
  closes that gap.

## `knowledge_read(area?, query?)`

**No arguments:** returns the vault's `README.md`, then the menu:

- every readable file, by path;
- one line per person in `projects/people/`: the file's title and its first line
  ("who they are"), plus "died" where `date_of_death` is set;
- the open projects and areas (with ids and names), and any closed project whose
  notes have not been sorted yet;
- each folder's rules (its main file's opening, or its `README.md`).

**`area`:** returns one whole file. Files are small and meant to be read entire.

- `area` is a path without `.md` (`projects/me/me`, `projects/people/sam-rivera`,
  `projects/health/records`), any old name on a file's `was:` line, or
  `project:<id>` for an object's main notes (`project:<id>/<name>` for a second
  file in its folder).
- The reply starts with a header line: the path and who owns it / what the
  reader may do (`owner: Alex — you may read it, not write it`).
- Derived values are rendered on the way out, never stored:
  `date_of_birth: 1969-07-04` becomes `date_of_birth: 1969-07-04  # age 57,
  birthday in 294 days`; with `date_of_death` set, "died …, aged …".
- A project's notes show its name (looked up, not stored in the file) and list
  its other files.
- **A miss never dead-ends**: a name that does not exist returns the menu, with
  a single near match used directly, or several near matches listed. A file
  matched by an old name on a `was:` line is returned.
- A file the reader may not read (closed, owned by someone else) is treated as
  not existing: the reply is the menu.

**`query`:** searches every readable file, project notes included.

- The unit is the **leaf section** (the text between two headings), with its
  heading path counted as text and printed with every hit
  (`projects/documents/documents.md § Documents > Passport`). A long section is split into
  paragraphs and top-level bullets so one rule ranks on its own.
- Ranking: BM25 over words; the exact word counts more than a shared stem; very
  common words count little; question words are dropped. If the owner writes in
  two scripts (Latin and Cyrillic, say), reduce every word to one skeleton so
  names match across them; a short concept list joins words with no letters in
  common, grown when a real question misses.
- **A hard budget** (around 9,000 characters): the best sections in full, then
  pointers (`file § heading path`) to the rest.
- Keyword search only. No embeddings.
- Both `area` and `query`: the file, followed by search results.

## `knowledge_write(area, content, section?, mode?)`

**Modes:**

- `append` (default): with `section`, appends inside that section at its end;
  without it, appends at the end of the file (a new topic).
- `replace_section`: replaces the named section whole. Used to supersede: the
  old line is kept, struck through, inside the new content. Refused if it
  would silently drop subsections the content does not contain.
- `delete_section`: removes the named section; content is ignored. Refused if
  the heading occurs more than once, or if the section holds subsections.
- **Any other mode is refused.** (An unknown mode once fell through to append and
  wrote a stray "-" into a plan.)

A section runs from its heading to the next heading of the same or higher
level. A missing section is refused with the list of headings the file has.

**Refusals, each with a message the model can act on:**

- **A new file must open with its title** (`# <name>`). For a file in a folder,
  the refusal quotes the folder's rules (main file or `README.md`), so the model
  learns the shape before the file exists in the wrong one.
- **Every file outside the top-level system files is born from an object**
  (`area='project:<id>'` or `project:<id>/<name>`), which writes the
  front matter with `project: <id>`. A hand-typed path would create notes that belong to
  nothing. Nothing new is created at the top level.
- **A heading the file already has is never added a second time.** An append
  whose content opens with an existing heading is refused, and the reply says to
  call again with that `section`, or to use `replace_section`.
- **Schema.** If the file has a fenced `schema` block, every entry this write
  adds or changes is checked: required fields present, listed values only, no
  unknown fields. Unchanged entries are not checked. The refusal lists each
  problem and the allowed values.
- **Access.** A write to a file the writer may not write is refused, naming the
  owner and saying the owner can share it. A closed file is treated as not
  existing.
- **Ownership fields.** Only the owner may change `owner` or `access`.
- **Empty content** is refused.

**On success:** the file is written, the change committed and pushed, and the
access log appended; the reply names the file, what was done, and the file's new word count.
A file created by a non-default user gets `owner: <user>` at the top. A write to
a closed project's notes adds a reminder that durable facts belong in an area.

### Schema block syntax

````
```schema
under: Items
field*: value-a | value-b | value-c
free_text_field:
```
````

- `under: <heading>` (optional): the section holding the entries, usually a
  top-level `# Items` heading so the `##` entries sit inside it. Without it,
  entries are the `##` sections after the block.
- An entry is a `##` heading followed by `key: value` lines; indented lines
  continue a value; the first line that is not a field ends the fields.
- `*` after the name: required. `a | b | c`: the only allowed values. No values:
  free text.

## `knowledge_share(area, level)`

Sets who may do what with a file, or with a project: every file of the project
the caller owns gets the same level.

- `level`: `edit` (default: everyone reads and writes; removes the `access`
  field), `read` (everyone reads, only the owner writes), `closed` (only the
  owner sees it).
- Only the owner may call it; anyone else is refused, naming the owner.
- Written as the `access` field in the file's front matter, committed and logged.
- A folder's main file or `README.md` decides for the files in that folder that
  say nothing themselves.

### Resolving a file's rule

1. The file's own `owner` and `access` (in its front matter).
2. Else the folder's main file (`<folder>/<folder>.md`), else the folder's
   `README.md`, walking up to the root. So `projects/partner/partner.md` with
   `owner: partner` gives every file in `projects/partner/` to the partner.
3. Else the defaults: the vault's default owner, `edit`. The vault's own rules at
   its root (`AGENTS.md`, `README.md`) default to `read`.

`can_read`: access is not `closed`, or the reader is the owner.
`can_write`: the writer is the owner, or access is `edit`.

## Tool descriptions matter

The model reads the tool descriptions on every call; they are part of the
contract. The original ones say, in substance:

- Read **before** asking the owner something about themselves, and before
  recommending anything.
- Search with the words the note would use, one need per query.
- Write when the owner states a preference, a constraint, a conclusion, or a
  correction. Do not ask permission for a fact they just told you.
- Decide where it goes first: pass `section` when the file already covers the
  topic. Durable facts go in areas; project-bound details in the project's notes.
- A rule about how the AI should do a task is a skill file, not a fact.
- Mark provenance: *(direct)* only for what the owner said; everything the AI
  concluded is *(inferred)*. Never overwrite: strike and add.
- Do not record anything undone, the conversation itself, or copies of data
  that lives elsewhere.

## Context injection

A surface that cannot be trusted to call `knowledge_read` unprompted (a bot on
a small model, say) should inject its user's profile whole (`projects/me/me.md`, or the
other person's profile file for their connector), plus the menu, into every
conversation. A few hundred words, no model call. This is what makes a new
session already know who it is talking to.

Inject the core of `projects/me/working-with-me.md` the same way (method.md §10):
the rules every reply needs, ending with the list of topic files to read before
each kind of work. In a connector, the server's instructions can name both files
and say to read them first.
